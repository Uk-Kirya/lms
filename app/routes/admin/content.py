import os

from app.database import get_async_db
from app.domain.content.model import PageDomain
from app.domain.options.model import OptionDomain
from app.domain.question.model import QuestionDomain
from app.models import Page, Question, Option
from app.schemas.option_schema import OptionBase
from app.schemas.page_schema import PageBase, PageUpdate
from app.schemas.question_schema import QuestionBase, QuestionCreate, QuestionUpdate
from app.settings import settings, UPLOAD_FOLDER
from app.template_config import templates
from app.utils.get_current_page import get_current_page
from app.utils.flash import set_flash
from app.utils.generate_tokens import csrf_token_gen, csrf_token_check
from app.utils.get_current_user import require_roles

from fastapi import APIRouter, Depends, Form, Request, File, UploadFile
from fastapi.responses import HTMLResponse

from fastapi.responses import JSONResponse, RedirectResponse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.logger_utils import log_error
from app.utils.upload import upload_photo

content = APIRouter(
    include_in_schema=True,
    prefix="/admin/content",
    tags=["Контент в панели администрирования"]
)


@content.get(
    path="/",
    summary="Категории контента"
)
async def content_page(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
) -> HTMLResponse:
    pages_count = (await db.execute(select(Page))).scalars().all()
    questions_count = (await db.execute(select(Question))).scalars().all()

    return templates.TemplateResponse(
        "admin/content/index.html",
        {
            "request": request,
            "pages_count": len(pages_count),
            "questions_count": len(questions_count)
        },
    )


@content.get(
    path="/pages",
    summary="Текстовые страницы"
)
async def content_pages(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
) -> HTMLResponse:
    pages = (await db.execute(select(Page))).scalars().all()

    return templates.TemplateResponse(
        "admin/content/pages.html",
        {
            "request": request,
            "pages": pages
        },
    )


@content.get(
    path="/pages/{slug}",
    summary="Текстовая страница"
)
async def content_page_detail(
        request: Request,
        page: Page = Depends(get_current_page),
        _: None = Depends(require_roles(['admin'])),
        csrf_token: str = Depends(csrf_token_gen)
) -> HTMLResponse:
    return templates.TemplateResponse(
        "admin/content/page_detail.html",
        {
            "request": request,
            "page": PageBase.model_validate(page),
            "csrf_token": csrf_token
        },
    )


@content.post(
    path="/pages/{slug}",
    summary='Сохранение страницы'
)
async def content_page_save(
        request: Request,
        page: Page = Depends(get_current_page),
        text: str = Form(None),
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
        csrf_token: None = Depends(csrf_token_check)
) -> RedirectResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url=f"/admin/content/pages", status_code=303)

    page_update = PageUpdate(
        text=text
    )

    page_domain = PageDomain(orm_page=page)
    page_domain.set_text(page_update.text)

    db.add(page)

    try:
        await db.commit()
        await set_flash(request=request, messages=['Данные страницы успешно сохранены!'], category="success")
    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(request=request, messages=['Возникла ошибка при сохранении страницы'], category="warning")

    return RedirectResponse(url="/admin/content/pages", status_code=303)


@content.get(
    path="/questions",
    summary="Вопрос-ответ"
)
async def content_questions(
        request: Request,
        db: AsyncSession = Depends(get_async_db),
        _: None = Depends(require_roles(['admin'])),
        csrf_token: str = Depends(csrf_token_gen)
) -> HTMLResponse:
    questions = (await db.execute(select(Question).order_by(Question.order, Question.id))).scalars().all()

    questions_schema = [QuestionBase.model_validate(question) for question in questions]

    return templates.TemplateResponse(
        "admin/content/questions.html",
        {
            "request": request,
            "questions": questions_schema,
            "csrf_token": csrf_token
        },
    )


@content.get(
    path="/questions/add",
    summary='Создание нового вопроса-ответа',
    response_class=HTMLResponse
)
async def content_questions_add(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        csrf_token: None = Depends(csrf_token_gen)
) -> HTMLResponse:
    return templates.TemplateResponse(
        "admin/content/questions_add.html",
        {
            "request": request,
            "csrf_token": csrf_token
        }
    )


@content.post(
    path="/questions/add",
    summary="Отправка данных на создание объекта",
    response_class=RedirectResponse
)
async def content_questions_add(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        csrf_token: None = Depends(csrf_token_check),
        db: AsyncSession = Depends(get_async_db),
        title: str = Form(None),
        text: str = Form(None),
        order: str = Form(None),
) -> RedirectResponse:
    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url=f"/admin/content/questions", status_code=303)

    request.session['form_data'] = {
        "values": {
            "title": title,
            "text": text,
            "order": order,
        },
        "errors": {}
    }

    if not title or title.strip() == '':
        data = {
            "message": 'Поле заголовок обязательно к заполнению',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['title'] = data

    if not order or order.strip() == '':
        data = {
            "message": 'Порядковый номер не может быть пустым',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['order'] = data
    else:
        try:
            order_int = int(order)
            if order_int < 0:
                data = {
                    "message": 'Значение не может быть ниже нуля',
                    "error": 'is-invalid',
                }
                request.session['form_data']['errors']['order'] = data
        except ValueError as e:
            log_error(request, e)
            data = {
                "message": 'Значение поля должно быть цифрой',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['order'] = data

    if len(request.session['form_data']['errors']) > 0:
        return RedirectResponse(url=f"/admin/content/questions/add", status_code=303)

    new_question = QuestionCreate(
        title=title,
        text=text,
        order=int(order)
    )

    question = Question(
        title=new_question.title,
        text=new_question.text,
        order=new_question.order
    )

    db.add(question)

    try:
        await db.commit()
        await set_flash(
            request=request,
            messages=['Вопрос-ответ успешно создан!'],
            category="success"
        )
    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['При создании вопроса-ответа возникла ошибка!'],
            category="danger"
        )

    return RedirectResponse(
        url="/admin/content/questions",
        status_code=303
    )


@content.post(
    path="/questions/delete",
    summary="Удаление вопроса-ответа",
    response_class=RedirectResponse
)
async def delete_question(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        csrf_token: None = Depends(csrf_token_check),
        db: AsyncSession = Depends(get_async_db),
        question: str = Form(None),
) -> RedirectResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url=f"/admin/content/questions", status_code=303)

    if not question or question.strip() == '':
        await set_flash(
            request=request,
            messages=['ID не передан в форму!'],
            category="warning"
        )

    try:
        question_int = int(question)
    except ValueError as e:
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['ID некорректный!'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/questions",
            status_code=303
        )

    question_obj = (await db.execute(select(Question).where(Question.id == question_int))).scalar_one_or_none()

    if not question_obj:
        await set_flash(
            request=request,
            messages=['Объект с таким ID не обнаружен!'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/questions",
            status_code=303
        )

    try:
        await db.delete(question_obj)
        await db.commit()
    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['Возникла ошибка при удалении вопроса-ответа!'],
            category="warning"
        )

    await set_flash(
        request=request,
        messages=["Вопрос-ответ успешно удален!"],
        category="success"
    )
    return RedirectResponse(
        url=f"/admin/content/questions",
        status_code=303
    )


@content.get(
    path="/questions/{question}/update",
    summary='Обновление вопроса-ответа',
    response_class=HTMLResponse
)
async def content_questions_update(
        request: Request,
        question: str,
        _: None = Depends(require_roles(['admin'])),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: None = Depends(csrf_token_gen),
) -> HTMLResponse or RedirectResponse:

    if not question or question.strip() == '':
        await set_flash(
            request=request,
            messages=['ID вопроса-ответа не передан в запрос']
        )
        return RedirectResponse(
            url=f"/admin/content/questions",
            status_code=303
        )

    try:
        question_int = int(question)
    except ValueError:
        await set_flash(
            request=request,
            messages=['ID некорректный!'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/questions",
            status_code=303
        )

    question_obj = (await db.execute(select(Question).where(Question.id == question_int))).scalar_one_or_none()
    if not question_obj:
        await set_flash(
            request=request,
            messages=['Такого объекта в базе данных не обнаружено!'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/questions",
            status_code=303
        )

    return templates.TemplateResponse(
        "admin/content/questions_update.html",
        {
            "request": request,
            "csrf_token": csrf_token,
            "question": QuestionBase.model_validate(question_obj)
        }
    )


@content.post(
    path="/questions/{question}/update",
    summary='Обновление вопроса-ответа отправка формы',
    response_class=RedirectResponse
)
async def content_questions_update(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: None = Depends(csrf_token_check),
        title: str = Form(None),
        text: str = Form(None),
        order: str = Form(None),
        question_id: str = Form(None),
) -> RedirectResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url=f"/admin/content/questions", status_code=303)

    request.session['form_data'] = {
        "values": {
            "title": title,
            "text": text,
            "order": order,
        },
        "errors": {}
    }

    if not title or title.strip() == '':
        data = {
            "message": 'Поле заголовок обязательно к заполнению',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['title'] = data

    if not order or order.strip() == '':
        data = {
            "message": 'Порядковый номер не может быть пустым',
            "error": 'is-invalid',
        }
        request.session['form_data']['errors']['order'] = data
    else:
        try:
            order_int = int(order)
            if order_int < 0:
                data = {
                    "message": 'Значение не может быть ниже нуля',
                    "error": 'is-invalid',
                }
                request.session['form_data']['errors']['order'] = data
        except ValueError as e:
            log_error(request, e)
            data = {
                "message": 'Значение поля должно быть цифрой',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['order'] = data

    if len(request.session['form_data']['errors']) > 0:
        return RedirectResponse(url=f"/admin/content/questions/{question_id}/update", status_code=303)

    try:
        question_int = int(question_id)
    except ValueError as e:
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['ID некорректный!'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/questions",
            status_code=303
        )

    question_obj = (await db.execute(select(Question).where(Question.id == question_int))).scalar_one_or_none()
    if not question_obj:
        await set_flash(
            request=request,
            messages=['Такого объекта в базе данных не обнаружено!'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/questions",
            status_code=303
        )

    question_update = QuestionUpdate(
        title=title,
        text=text,
        order=order,
    )

    question_domain = QuestionDomain(orm_question=question_obj)
    question_domain.set_title(question_update.title)
    question_domain.set_text(question_update.text)
    question_domain.set_order(question_update.order)

    db.add(question_obj)

    try:
        await db.commit()
        await set_flash(
            request=request,
            messages=['Вопрос-ответ успешно обновлен!'],
            category="success"
        )
    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['При обновлении вопроса-ответа возникла ошибка!'],
            category="danger"
        )

    return RedirectResponse(
        url="/admin/content/questions",
        status_code=303
    )


@content.get(
    path="/options",
    summary="Общие настройки",
    response_class=HTMLResponse
)
async def get_options(
        request: Request,
        _: None = Depends(require_roles(['admin']))
) -> HTMLResponse:

    return templates.TemplateResponse(
        "admin/content/options.html",
        {
            "request": request,
        },
    )


@content.get(
    path="/options/{option}/update",
    summary="Обновление опции сайта",
    response_class=HTMLResponse
)
async def option_update(
        request: Request,
        option: str,
        _: None = Depends(require_roles(['admin'])),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: str = Depends(csrf_token_gen)
) -> HTMLResponse or RedirectResponse:

    if not option or option.strip() == '':
        await set_flash(
            request=request,
            messages=['ID опции не передано в запрос']
        )
        return RedirectResponse(
            url=f"/admin/content/questions",
            status_code=303
        )

    try:
        option_int = int(option)
    except ValueError:
        await set_flash(
            request=request,
            messages=['ID некорректный!'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/options",
            status_code=303
        )

    option_obj = (await db.execute(select(Option).where(Option.id == option_int))).scalar_one_or_none()
    if not option_obj:
        await set_flash(
            request=request,
            messages=['Такого объекта в базе данных не обнаружено!'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/options",
            status_code=303
        )

    return templates.TemplateResponse(
        "admin/content/option_update.html",
        {
            "request": request,
            "csrf_token": csrf_token,
            "option": OptionBase.model_validate(option_obj)
        }
    )


@content.post(
    path="/options/{option}/update",
    summary='Обновление опции сайта',
    response_class=RedirectResponse
)
async def content_questions_update(
        request: Request,
        _: None = Depends(require_roles(['admin'])),
        db: AsyncSession = Depends(get_async_db),
        csrf_token: None = Depends(csrf_token_check),
        text: str = Form(None),
        image: UploadFile | None = File(None),
        option_id: str = Form(None),
) -> RedirectResponse:

    if settings.DEMO:
        await set_flash(request=request, messages=["В DEMO режиме нельзя вносить изменения!"], category="warning")
        return RedirectResponse(url=f"/admin/content/options", status_code=303)

    request.session['form_data'] = {
        "values": {
            "text": text,
        },
        "errors": {}
    }

    try:
        option_int = int(option_id)
    except ValueError as e:
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['Неверно передан ID в форму'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/options/",
            status_code=303
        )

    option_obj = (await db.execute(select(Option).where(Option.id == option_int))).scalar_one_or_none()
    if not option_obj:
        await set_flash(
            request=request,
            messages=['Такого объекта в базе данных не обнаружено!'],
            category="warning"
        )
        return RedirectResponse(
            url=f"/admin/content/options/",
            status_code=303
        )

    option_domain = OptionDomain(orm_option=option_obj)
    option_domain.set_text(text)

    if image and image.filename:

        image_path = await upload_photo(image, f'options')

        if image_path:
            if option_obj.image:
                old_image = os.path.join(UPLOAD_FOLDER, option_obj.image)
                if os.path.exists(old_image):
                    os.remove(old_image)
            option_domain.set_image(str(image_path))
        else:
            data = {
                "message": 'Неверный формат или размер файла!',
                "error": 'is-invalid',
            }
            request.session['form_data']['errors']['image'] = data
            return RedirectResponse(
                url=f"/admin/content/options",
                status_code=303
            )

    db.add(option_obj)

    try:
        await db.commit()
        await set_flash(
            request=request,
            messages=['Опция успешно обновлена!'],
            category="success"
        )
    except Exception as e:
        await db.rollback()
        log_error(request, e)
        await set_flash(
            request=request,
            messages=['При обновлении опции возникла ошибка!'],
            category="danger"
        )

    return RedirectResponse(
        url="/admin/content/options/",
        status_code=303
    )


@content.delete(
    path="/delete-image-option/{option_id}",
    summary="Удаление картинки опции"
)
async def delete_option_image(
    request: Request,
    option_id: str,
    db: AsyncSession = Depends(get_async_db),
    require_role: None = Depends(require_roles(['admin'])),
    _: None = Depends(csrf_token_check),
) -> JSONResponse:

    try:
        option_id = int(option_id)
        result = await db.execute(select(Option).where(Option.id == option_id))
        option_obj = result.scalar_one_or_none()
        if not option_obj:
            return JSONResponse(
                status_code=200,
                content={
                    "status": "error",
                    "message": "Опция не найдена"
                }
            )
    except ValueError as e:
        log_error(request, e)
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "Неверный ID опции"
            }
        )

    if settings.DEMO:
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "В DEMO режиме нельзя вносить изменения!"
            }
        )

    if not option_obj.image:
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": "У опции нет картинки"
            }
        )

    try:
        image = os.path.join(
            UPLOAD_FOLDER,
            option_obj.image.lstrip("/\\")
        )

        if os.path.exists(image):
            os.remove(image)

        option_domain = OptionDomain(orm_option=option_obj)
        option_domain.set_image(str(''))

        db.add(option_obj)
        await db.commit()

        return JSONResponse(
            status_code=200,
            content={
                "status": "ok",
                "message": "Картинка успешно удалена"
            }
        )

    except Exception as e:
        await db.rollback()
        log_error(request, e)
        return JSONResponse(
            status_code=200,
            content={
                "status": "error",
                "message": f"Ошибка при удалении: {str(e)}"
            }
        )
