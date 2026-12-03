import os
from datetime import datetime

from dateutil.relativedelta import relativedelta
from starlette.responses import RedirectResponse

from app.database import get_async_db
from app.domain.payment.model import PaymentDomain
from app.domain.user.model import UserDomain
from app.schemas.payment_schema import PaymentBase, PaymentCreate
from app.settings import settings
from app.template_config import templates
from app.utils.flash import set_flash
from app.utils.generate_tokens import csrf_token_gen, csrf_token_check
from app.utils.get_current_payment import get_current_payment
from app.utils.get_current_user import require_roles

from fastapi import APIRouter, Depends, Request, Query, Form, UploadFile, File
from fastapi.responses import HTMLResponse, StreamingResponse
from math import ceil

from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, Payment as Pay
from app.utils.logger_utils import log_error

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from io import BytesIO

from app.utils.upload import upload_receipt_file, RECEIPT_STORAGE_FOLDER

payments = APIRouter(
    include_in_schema=True,
    prefix="/admin/payments",
    tags=["Платежи"]
)


@payments.get(
    path="/",
    summary="Список платежей",
    response_class=HTMLResponse
)
async def get_payments(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: str = Depends(csrf_token_gen),
        page: int = Query(1, ge=1),
        query: str | None = Query(None, description="E-mail или ID платежа"),

        status: str = Query(None, description="Статус платежа"),
        method: str = Query(None, description="Тип платежа"),
        product: str = Query(None, description="Продукт"),
        sort: str | None = Query(None, description="Сортировка"),
        check: str = Query(None, description="Наличие чека"),

        search_result=False,
        query_text=None,
) -> HTMLResponse:
    page_size = 50

    stmt = select(Pay)

    if query:
        query = query.strip()
        if query.isdigit():
            stmt = stmt.where(Pay.id == int(query))
            query_text = f'с ID «{query}»'
        else:
            stmt = stmt.where(Pay.email.ilike(f"%{query}%"))
            query_text = f'с E-mail «{query}»'

        search_result = True

    if status:
        status = status
        if status == 'all':
            stmt = stmt
        else:
            stmt = stmt.where(Pay.status == status)

    if method:
        method = method
        if method == 'all':
            stmt = stmt
        else:
            stmt = stmt.where(Pay.method == method)

    if product:
        product = product
        if product == 'all':
            stmt = stmt
        else:
            stmt = stmt.where(Pay.product == product)

    if check:
        check = check
        if check == 'all':
            stmt = stmt
        elif check == 'with_check':
            stmt = stmt.where(
                or_(
                    Pay.receipt_url.is_not(None),
                    Pay.receipt_file.is_not(None)
                )
            )
        elif check == 'without_check':
            stmt = stmt.where(
                Pay.receipt_url.is_(None),
                Pay.receipt_file.is_(None)
            )

    total_payments = len((await db.execute(stmt)).scalars().all())

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    if sort == 'asc':
        stmt = stmt.order_by(Pay.created_at.asc())
    else:
        stmt = stmt.order_by(Pay.created_at.desc())

    result = await db.execute(stmt)
    payments = result.scalars().all()
    payment_schema = [PaymentBase.model_validate(payment) for payment in payments]

    total_pages = ceil(total_payments / page_size)

    return templates.TemplateResponse(
        "admin/payments/index.html",
        {
            "request": request,
            "csrf_token": csrf_token,
            "total_pages": total_pages,
            "page": page,
            "query": query,
            "total_payments": True if (len((await db.execute(select(Pay))).scalars().all()) > 0) else False,
            "query_text": query_text,
            "search_result": search_result,
            "payments": payment_schema,

            "status": status,
            "method": method,
            "product": product,
            "sort": sort,
            "check": check,

            "query_params_status": f"&status={status}" if status else '',
            "query_params_method": f"&method={method}" if method else '',
            "query_params_product": f"&product={product}" if product else '',
            "query_params_sort": f"&sort={sort}" if sort else '',
            "query_params_check": f"&check={check}" if check else '',
        },
    )


@payments.get(
    path="/create",
    summary="Создание платежа",
    response_class=HTMLResponse
)
async def create_payment(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        csrf_token: str = Depends(csrf_token_gen)
) -> HTMLResponse:
    """
    Создание платежа
    """

    return templates.TemplateResponse(
        "admin/payments/create.html",
        {
            "request": request,
            "csrf_token": csrf_token,
        },
    )


@payments.post(
    path="/create",
    summary="Создание платежа"
)
async def create_payment(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: None = Depends(csrf_token_check),
        email: str = Form(default=None, description="E-mail"),
        price: str = Form(default=None, description="Стоимость"),
        product: str = Form(default=None, description="Продукт"),
        support_duration: str = Form(default=None, description="Дата окончания Поддержки"),
        receipt_url: str = Form(default=None, description="Ссылка на чек"),
        receipt_file: UploadFile | None = File(None),
) -> RedirectResponse:
    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url="/admin/payments/create", status_code=303)

    request.session['form_data'] = {
        "values": {
            "email": email,
            "price": price,
            "product": product,
            "receipt_url": receipt_url
        },
        "errors": {}
    }

    existing_user = None

    if not email or not email.strip():
        data = {
            "message": 'Поле E-mail обязательно к заполнению!',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['email'] = data
    else:
        if "@" not in email:
            data = {
                "message": 'E-mail имеет некорректный формат!',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['email'] = data
        else:
            existing_user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()

            if not existing_user:
                data = {
                    "message": 'Пользователя с таким E-mail не существует!',
                    "error": 'is-invalid',
                }
                request.session['form_data']['errors']['email'] = data

            if existing_user and not existing_user.is_verified:
                data = {
                    "message": 'Данный пользователь не подтвердил свой E-mail!',
                    "error": 'is-invalid',
                }
                request.session['form_data']['errors']['email'] = data

            if existing_user and not existing_user.is_active:
                data = {
                    "message": 'Данный пользователь не активен!',
                    "error": 'is-invalid',
                }
                request.session['form_data']['errors']['email'] = data

    if not price or not price.strip():
        request.session['form_data']['errors']['price'] = {
            "message": "Введите стоимость!",
            "error": "is-invalid",
        }
    else:
        try:
            price = int(price)

            if price <= 0:
                request.session['form_data']['errors']['price'] = {
                    "message": "Стоимость должна быть больше нуля!",
                    "error": "is-invalid",
                }

        except ValueError:
            request.session['form_data']['errors']['price'] = {
                "message": "Стоимость должна быть числом!",
                "error": "is-invalid",
            }

    if not product or not product.strip() or product not in ["Premium", "VIP"]:
        request.session['form_data']['errors']['product'] = {
            "message": "Неверные услуги!",
            "error": "is-invalid",
        }

    if len(request.session['form_data']['errors']) > 0:
        return RedirectResponse(url="/admin/payments/create", status_code=303)

    if existing_user:
        user_domain = UserDomain(orm_user=existing_user)
        if support_duration:
            user_domain.set_support_duration(datetime.strptime(support_duration, "%Y-%m-%d").date())

    try:
        payment_schema = PaymentCreate(
            email=email,
            method="manual",
            status="succeeded",
            price=price,
            currency=settings.CURRENCY,
            product=product,
            receipt_url=receipt_url,
        )

        payment = Pay(**payment_schema.model_dump())

        db.add(payment)

        # Получаем payment.id
        await db.flush()

        if receipt_file and receipt_file.filename:
            receipt_file_path = await upload_receipt_file(
                receipt_file,
                str(payment.id)
            )

            payment.receipt_file = receipt_file_path

        await db.commit()

    except Exception as e:
        await db.rollback()
        log_error(request, e)

        await set_flash(
            request=request,
            messages=["При создании платежа возникла ошибка!"],
            category="danger",
        )

        return RedirectResponse(
            url="/admin/payments/create",
            status_code=303,
        )

    await set_flash(
        request=request,
        messages=["Платеж успешно создан!"],
        category="success",
    )

    return RedirectResponse(
        url="/admin/payments/",
        status_code=303,
    )


@payments.get(
    path="/export-excel",
    summary="Выгрузка платежей в Excel"
)
async def export_payments_excel(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        db: AsyncSession = Depends(get_async_db),
        query: str = Query(default="", description="Поиск по email или ID"),
        status: str = Query(default="all", description="Статус платежа"),
        method: str = Query(default="all", description="Тип платежа"),
        product: str = Query(default="all", description="Продукт"),
        sort: str = Query(default="desc", description="Сортировка"),
        check: str = Query(default="all", description="Наличие чека"),
):
    async def get_filtered_payments(
            db: AsyncSession = Depends(get_async_db),
            query: str = "",
            status: str = "all",
            method: str = "all",
            product: str = "all",
            sort: str = "desc",
            check: str = "all",
    ):
        stmt = select(Pay)

        # Фильтры
        if query:
            if query.isdigit():
                stmt = stmt.where(Pay.id == int(query))
            else:
                stmt = stmt.where(Pay.email.ilike(f"%{query}%"))

        if status:
            status = status
            if status == 'all':
                stmt = stmt
            else:
                stmt = stmt.where(Pay.status == status)

        if method:
            method = method
            if method == 'all':
                stmt = stmt
            else:
                stmt = stmt.where(Pay.method == method)

        if product:
            product = product
            if product == 'all':
                stmt = stmt
            else:
                stmt = stmt.where(Pay.product == product)

        if check:
            check = check
            if check == 'all':
                stmt = stmt
            elif check == 'with_check':
                stmt = stmt.where(
                    or_(
                        Pay.receipt_url.is_not(None),
                        Pay.receipt_file.is_not(None)
                    )
                )
            elif check == 'without_check':
                stmt = stmt.where(
                    Pay.receipt_url.is_(None),
                    Pay.receipt_file.is_(None)
                )

        # Сортировка
        if sort == "desc":
            stmt = stmt.order_by(Pay.created_at.desc())
        else:
            stmt = stmt.order_by(Pay.created_at.asc())

        result = await db.execute(stmt)
        return result.scalars().all()

    # Получаем данные с теми же фильтрами, что и на странице
    payments_data = await get_filtered_payments(
        db=db,
        query=query,
        status=status,
        method=method,
        product=product,
        sort=sort,
        check=check,
    )

    # Создаем Excel файл
    wb = Workbook()
    ws = wb.active
    ws.title = "Платежи"

    # Стили
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="2F5597", end_color="2F5597", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin")
    )

    # Заголовки
    headers = [
        "ID", "E-mail", "Дата создания", "Тип платежа",
        "Статус", "Сумма", "Валюта", "Продукт", "Ссылка на чек", "Чек"
    ]

    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = border

    # Статусы для отображения
    status_map = {
        "pending": "Создан",
        "waiting_for_capture": "Ожидает оплаты",
        "succeeded": "Оплачен",
        "canceled": "Отменен",
        "refunded": "Возврат"
    }

    method_map = {
        "online": "Онлайн",
        "manual": "Ручной"
    }

    # Заполняем данные
    for row_idx, payment in enumerate(payments_data, start=2):
        row_data = [
            payment.id,
            payment.email,
            payment.created_at.strftime("%d.%m.%Y %H:%M") if payment.created_at else "",
            method_map.get(payment.method, payment.method),
            status_map.get(payment.status, payment.status),
            payment.price,
            payment.currency,
            payment.product,
            payment.receipt_url,
            payment.receipt_file,
        ]

        for col_idx, value in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = border
            cell.alignment = Alignment(horizontal="left", vertical="center")

            # Цвет для статуса
            if col_idx == 5:  # Статус
                if payment.status == "succeeded":
                    cell.fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
                elif payment.status == "canceled":
                    cell.fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
                elif payment.status == "refunded":
                    cell.fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")

            # Сумма выравнивается вправо
            if col_idx in [6]:  # Сумма
                cell.alignment = Alignment(horizontal="right", vertical="center")

            if col_idx == 10 and payment.receipt_file:
                cell.value = "Открыть чек"
                cell.hyperlink = str(
                    request.url_for(
                        "payment_file",
                        payment_id=payment.id
                    )
                )

    # Автоматическая ширина колонок
    for col_idx in range(1, len(headers) + 1):
        column_letter = get_column_letter(col_idx)
        max_length = len(headers[col_idx - 1])
        for row_idx in range(2, len(payments_data) + 2):
            cell_value = ws.cell(row=row_idx, column=col_idx).value
            if cell_value:
                max_length = max(max_length, len(str(cell_value)))
        adjusted_width = min(max_length + 3, 50)  # Максимум 50 символов
        ws.column_dimensions[column_letter].width = adjusted_width

    # Строка с итогами
    total_row = len(payments_data) + 2
    total_cell = ws.cell(row=total_row, column=1, value="Итого:")
    total_cell.font = Font(bold=True)

    total_sum = sum(p.price for p in payments_data)
    ws.cell(row=total_row, column=6, value=total_sum)
    ws.cell(row=total_row, column=6).font = Font(bold=True)
    ws.cell(row=total_row, column=6).alignment = Alignment(horizontal="right")

    # Сохраняем в буфер
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    # Формируем имя файла
    import datetime
    filename = f"payments_export_{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M')}.xlsx"

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@payments.get(
    path="/update/{payment}",
    summary="Редактирование платежа",
    response_class=HTMLResponse
)
async def update_payment(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        csrf_token: str = Depends(csrf_token_gen),
        payment: Pay = Depends(get_current_payment)
) -> HTMLResponse:
    """
    Редактирование платежа
    """

    return templates.TemplateResponse(
        "admin/payments/update.html",
        {
            "request": request,
            "csrf_token": csrf_token,
            "payment": PaymentBase.model_validate(payment),
        },
    )


@payments.post(
    path="/update/{payment}",
    summary="Редактирование платежа",
    response_class=RedirectResponse
)
async def update_payment(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: str = Depends(csrf_token_check),
        payment: Pay = Depends(get_current_payment),
        status: str = Form(default=None, description="Статус платежа"),
        receipt_url: str = Form(default=None, description="Ссылка на чек"),
        receipt_file: UploadFile | None = File(None),
) -> RedirectResponse:
    """
    Редактирование платежа
    """

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url="/admin/payments/create", status_code=303)

    request.session['form_data'] = {
        "values": {
            "status": status,
        },
        "errors": {}
    }

    STATUS_CODES = [
        "succeeded",
        "pending",
        "waiting_for_capture",
        "canceled",
        "refunded"
    ]

    if payment.method == "manual":
        if not status or not status.strip() or status not in STATUS_CODES:
            request.session['form_data']['errors']['status'] = {
                "message": "Необходимо указать корректный статус!",
                "error": "is-invalid",
            }

    if len(request.session['form_data']['errors']) > 0:
        return RedirectResponse(url=f"/admin/payments/update/{payment.id}", status_code=303)

    payment_domain = PaymentDomain(orm_payment=payment)
    if payment.method == 'manual':
        payment_domain.set_status(status)
    payment_domain.set_receipt_url(receipt_url)

    if receipt_file and receipt_file.filename:

        receipt_file_path = await upload_receipt_file(receipt_file, f'{payment.id}')

        if receipt_file_path:
            if payment.receipt_file:
                old_file = os.path.join(RECEIPT_STORAGE_FOLDER, payment.receipt_file.lstrip("/\\"))
                if os.path.exists(old_file):
                    os.remove(old_file)
            payment_domain.set_receipt_file(str(receipt_file_path))
        else:
            data = {
                "message": 'Неверный формат или размер файла!',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['file'] = data

    db.add(payment_domain.get_payment_orm())

    try:
        await db.commit()
        await set_flash(request=request, messages=['Оплата успешно обновлена!'], category='success')
        return RedirectResponse(url="/admin/payments/", status_code=303)
    except Exception as e:
        log_error(request, e)
        await db.rollback()
        await set_flash(request=request, messages=['При обновлении оплаты возникла ошибка!'], category='danger')
        return RedirectResponse(url="/admin/payments", status_code=303)


@payments.post(
    path="/update-payment-status/{payment}",
    summary="Обновление статуса платежа",
    response_class=RedirectResponse
)
async def update_payment_status(
        request: Request,
        next_url_success: str = Form(default=None, description='Переадресация при успехе'),
        next_url_error: str = Form(default=None, description='Переадресация при ошибке формы'),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: str = Depends(csrf_token_check),
        payment: Pay = Depends(get_current_payment),
) -> RedirectResponse:
    """
    Обновление статуса платежа
    """

    if not next_url_success or not next_url_success.strip():
        next_url_success = '/'

    if not next_url_error or not next_url_error.strip():
        next_url_success = '/'

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url="/admin/payments/", status_code=303)

    from yookassa import Configuration, Payment
    Configuration.account_id = settings.ACCOUNT_ID_YOOKASSA
    Configuration.secret_key = settings.SECRET_KEY_YOOKASSA

    stmt = select(User).where(User.email == payment.email)

    try:
        user_obj = (await db.execute(stmt)).scalar_one_or_none()
    except Exception as e:
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['Пользователь в платеже не обнаружен или удален!'],
            category='warning'
        )
        return RedirectResponse(url=next_url_error, status_code=303)

    try:
        payment_obj = Payment.find_one(payment.external_id)
    except Exception as e:
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['Данный платеж не обнаружен в базе Юкасса!'],
            category='warning'
        )
        return RedirectResponse(url=next_url_error, status_code=303)

    user_obj_domain = UserDomain(user_obj)
    payment_obj_domain = PaymentDomain(payment)

    message_alert = 'Статус платежа обновлен!'

    month_pay = ''
    full_pay = ''

    if payment_obj.status == 'succeeded':

        if payment.price == month_pay:
            user_obj_domain.set_support_duration(
                (payment_obj_domain.created_at + relativedelta(months=1)).date()
            )
            message_alert = 'Вы оплатили курс на месяц!'

        if payment.price == full_pay:
            user_obj_domain.set_support_duration(
                (payment_obj_domain.created_at + relativedelta(months=6)).date()
            )
            message_alert = 'Вы оплатили полный курс!'

        if hasattr(payment_obj, 'receipt') and payment_obj.receipt is not None:
            receipt_data = payment_obj.receipt
            payment_obj_domain.set_receipt_url(receipt_data)

    payment_obj_domain.set_status(payment_obj.status)

    try:
        await db.commit()
        await set_flash(request=request, messages=[message_alert], category='success')
        return RedirectResponse(url=next_url_success, status_code=303)
    except Exception as e:
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['Возникла ошибка при обновлении статуса платежа!'],
            category='danger'
        )
        return RedirectResponse(url=next_url_error, status_code=303)
