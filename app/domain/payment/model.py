from datetime import datetime

from app.models import Payment as PaymentModel


class PaymentDomain:
    """
    Доменная часть Платежа
    """

    def __init__(self, orm_payment: PaymentModel) -> None:
        self._payment = orm_payment

    @property
    def id(self):
        return self._payment.id

    @property
    def email(self):
        return self._payment.email

    @property
    def method(self):
        return self._payment.method

    @property
    def status(self):
        return self._payment.status

    @property
    def price(self):
        return self._payment.price

    @property
    def currency(self):
        return self._payment.currency

    @property
    def product(self):
        return self._payment.product

    @property
    def receipt_url(self):
        return self._payment.receipt_url

    @property
    def receipt_file(self):
        return self._payment.receipt_file

    @property
    def external_id(self):
        return self._payment.external_id

    @property
    def created_at(self):
        return self._payment.created_at

    def set_email(self, value: str) -> None:
        self._payment.email = value

    def set_method(self, value: str) -> None:
        self._payment.method = value

    def set_status(self, value: str) -> None:
        self._payment.status = value

    def set_price(self, value: int) -> None:
        self._payment.price = value

    def set_currency(self, value: str) -> None:
        self._payment.currency = value

    def set_product(self, value: str) -> None:
        self._payment.product = value

    def set_receipt_url(self, value: str) -> None:
        self._payment.receipt_url = value

    def set_receipt_file(self, value: str) -> None:
        self._payment.receipt_file = value

    def set_external_id(self, value: str) -> None:
        self._payment.external_id = value

    def get_payment_created_at(self):
        return self._payment.created_at

    def get_payment_orm(self) -> PaymentModel:
        return self._payment
