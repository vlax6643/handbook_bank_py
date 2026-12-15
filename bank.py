import datetime as _dt
import itertools as _it
from dataclasses import dataclass, field
from enum import Enum

# =============================== КОНСТАНТЫ ===============================
DEFAULT_CARD_INFO_FIELDS = [
    "card_id",
    "user_id",
    "phone",
    "bank_name",
    "bank_bic",
    "acc_id",
    "pan",
    "payment_system",
    "currency",
    "status",
    "issue_date",
    "expiry_date",
    "balance",
    "cashback_balance",
    "user_cards",
]
DEFAULT_ACCOUNT_BALANCE = 0.00
DEFAULT_CASHBACK_BALANCE = 0.00
CARD_CURRENCY = "RUB"
DEFAULT_PAYMENT_SYSTEM = "MIR"

ACCOUNT_TYPE_CODE = "40817"  # тип счета для физлиц
ACCOUNT_BRANCH = "0000"  # отсутствие филиалов у банка
ACCOUNT_CURRENCY = "810"  # идентификатор для рублёвых операций

EMPTY_PAN = "0000000000000000"

BIN_BY_SYSTEM = {
    "MIR": "220400",
    "VISA": "400000",
    "MASTERCARD": "510000",
}
DEFAULT_CASHBACK_TRANSACTION = 0.00

TRANSACTION_HISTORY_HEADER = [
    "timestamp,type,from_card,to_card,amount,mcc,cashback,description"
]
DEPOSIT_DESCRIPTION = "{amount:.2f}₽ → карта #{card_id}"
TRANSFER_DESCRIPTION = "{amount:.2f}₽: карта #{from_card} → карта #{to_card}"
PAY_DESCRIPTION = "{amount:.2f}₽ (MCC: {mcc}) с карты #{card_id}"
BALANCE_DESCRIPTION = "Баланс: {balance:.2f}₽"
CB_DEBIT_PAY_DESCRIPTION = "{amount:.2f}₽ (MCC: {mcc}) с карты #{card_id} (кешбэк {cashback_amount:.2f}₽)"
SAVING_INTEREST_DESCRIPTION = "Начислены проценты {interest:.2f}₽ по накопительной карте #{card_id}"

DEBIT_DEFAULT_CASHBACK_RATE = 0.03  # кешбэк для дебитовой карты с кешбэком
SAVING_CARD_DEFAULT_INTEREST = 0.015  # процентная ставка для накопительной карты

# =============================== ГЕНЕРАТОРЫ ДАННЫХ ===============================
ISSUE_DATE_START = _dt.date(2022, 1, 1)
ISSUE_DATE_GENERATOR = (ISSUE_DATE_START + _dt.timedelta(days=i) for i in _it.count())
EXPIRY_YEARS = 4
# Сам генератор и функция для выдачи нужного timestamp
TIMESTAMP_START = _dt.datetime(2022, 1, 1, 9, 0, 0)


def timestamp_generator():
    for i in _it.count():
        base_date = TIMESTAMP_START + _dt.timedelta(days=i)
        hour = 9 + (i * 3) % 10  # цикличное смещение часа
        minute = (i * 7) % 60  # цикличное смещение минут
        second = (i * 11) % 60  # цикличное смещение секунд
        yield base_date.replace(hour=hour % 24, minute=minute, second=second)


TIMESTAMP_GENERATOR = timestamp_generator()


def next_timestamp_after(issue_date: _dt.date) -> _dt.datetime:
    """
    Возвращает ближайший timestamp из генератора, который позже issue_date.
    """
    while True:
        ts = next(TIMESTAMP_GENERATOR)
        if ts.date() > issue_date:
            return ts


# =============================== ENUM'Ы ===============================
class CardStatus(Enum):
    ACTIVE = "Active"
    CLOSED = "Closed"
    BLOCKED = "Blocked"


CARD_STATUS = CardStatus.ACTIVE


class TransactionType(Enum):
    DEPOSIT = "deposit"
    TRANSFER = "transfer"
    PAY = "pay"
    INTEREST = "interest"


# ============================== ОСНОВНЫЕ КЛАССЫ ===============================
@dataclass
class User:
    last_name: str
    first_name: str
    pin: str
    phone: str
    user_id: int

    accounts: list = field(default_factory=list)
    cards: list = field(default_factory=list)

    def change_pin(self, old_pin, new_pin):
        if self.pin == old_pin:
            self.pin = new_pin


@dataclass
class Account:
    owner: User = field(repr=False, compare=False)
    acc_id: str
    balance: float = DEFAULT_ACCOUNT_BALANCE
    cashback_balance: float = DEFAULT_CASHBACK_BALANCE


@dataclass
class Transaction:
    from_card: int | None  # с какой карты снимаются деньги
    to_card: int | None  # на какую карту добавляются деньги
    amount: float  # количество средств
    type: str  # тип транзакции: deposit, pay, transfer, interest
    mcc: str | None  # код покупки транзакции, например 5812 - места общественного питания
    description: str  # краткое пояснение к транзнакции
    timestamp: _dt.datetime  # дата, время осуществления транзакции
    cashback: float = DEFAULT_CASHBACK_TRANSACTION

    def to_csv(self, sign=""):
        fields = [
            str(self.timestamp),
            self.type,
            "" if self.from_card is None else str(self.from_card),
            "" if self.to_card is None else str(self.to_card),
            f"{sign}{self.amount:.2f}₽",
            "" if self.mcc is None else self.mcc,
            f"{self.cashback:.2f}₽",
            self.description,
        ]
        return ",".join(fields)


class Card:
    def __init__(
            self,
            account,
            card_id,
            payment_system=DEFAULT_PAYMENT_SYSTEM,
            pan=EMPTY_PAN,
            issue_date=None,
            expiry_date=None,
            currency=CARD_CURRENCY,
            status=CARD_STATUS,
            bank=None,
    ):
        self.account = account
        self.card_id = card_id
        self.payment_system = payment_system
        self.pan = pan
        self.issue_date = issue_date
        self.expiry_date = expiry_date
        self.currency = currency
        self.status = status
        self.bank = bank

        # Обновляем дату заведения и срок окончания карты
        if self.issue_date is None:
            self.issue_date = next(ISSUE_DATE_GENERATOR)
        if self.expiry_date is None and self.issue_date is not None:
            self.expiry_date = _dt.date(
                self.issue_date.year + EXPIRY_YEARS,
                self.issue_date.month,
                self.issue_date.day,
            )

    def get_card_info(self, fields: list = None):
        user = self.account.owner

        data = {
            "bank_name": f"Банк:          {self.bank.name}",
            "bank_bic": f"БИК банка:     {self.bank.bic}",
            "card_id": f"Карта #{self.card_id}",
            "user_id": f"Пользователь:  {user.user_id} — {user.last_name} {user.first_name}",
            "phone": f"Телефон:       {user.phone}",
            "pan": f"PAN:           {self.pan}",
            "acc_id": f"Счёт:          {self.account.acc_id}",
            "payment_system": f"Плат. система: {self.payment_system}",
            "currency": f"Валюта:        {self.currency}",
            "status": f"Статус:        {self.status.value}",
            "issue_date": f"Выпуск:        {self.issue_date}",
            "expiry_date": f"Срок:          {self.expiry_date}",
            "user_cards": f"Карты пользователя: {[card.pan for card in user.cards]}",
            "cashback_balance": f"Кешбэк:        {self.account.cashback_balance:.2f}₽",
            "balance": f"Баланс:        {self.account.balance:.2f}₽",
        }
        if fields is None:
            fields = DEFAULT_CARD_INFO_FIELDS
        return (
                "\n".join([data[field] for field in fields if field in data])
                + "\n"
                + "-" * 50
        )

    def __repr__(self):
        return (
            f"Card(card_id={self.card_id}, pan={self.pan}, account={self.account}, "
            f"status={self.status}, issue_date={self.issue_date}, expiry_date={self.expiry_date})"
        )

    def close(self):
        self.status = CardStatus.CLOSED

    def get_balance(self):
        return BALANCE_DESCRIPTION.format(balance=self.account.balance)

    def deposit(self, value):
        self.account.balance += value
        new_transaction = Transaction(
            None,
            self.card_id,
            value,
            TransactionType.DEPOSIT.value,
            None,
            DEPOSIT_DESCRIPTION.format(amount=value, card_id=self.card_id),
            next_timestamp_after(self.issue_date)
        )
        self.bank.transaction_log.append(new_transaction)

    def pay(self, amount, mcc):
        self.account.balance -= amount
        pay_transaction = Transaction(
            self.card_id,
            None,
            amount,
            TransactionType.PAY.value,
            mcc,
            PAY_DESCRIPTION.format(amount=amount, mcc=mcc, card_id=self.card_id),
            next_timestamp_after(self.issue_date)
        )
        self.bank.transaction_log.append(pay_transaction)

    def transfer(self, target_card, amount):
        self.account.balance -= amount
        target_card.account.balance += amount
        latest_issue = max(self.issue_date, target_card.issue_date)
        timestamp = next_timestamp_after(latest_issue)
        transfer_transaction = Transaction(
            to_card=target_card.card_id,
            from_card=self.card_id,
            amount=amount,
            type=TransactionType.TRANSFER.value,
            mcc=None,
            description=TRANSFER_DESCRIPTION.format(amount=amount, from_card=self.card_id, to_card=target_card.card_id),
            timestamp=timestamp
        )
        self.bank.transaction_log.append(transfer_transaction)

    def get_transaction_history(self):
        history = list(TRANSACTION_HISTORY_HEADER)
        for t in sorted(self.bank.transaction_log, key=lambda t: t.timestamp):
            if t.to_card == self.card_id:
                history.append(t.to_csv("+"))
            elif t.from_card == self.card_id:
                history.append(t.to_csv("-"))
        return history


class SimpleDebitCard(Card):
    pass


class CashbackDebitCard(Card):
    def __init__(self, *args, cashback_rate=DEBIT_DEFAULT_CASHBACK_RATE, **kwargs):
        super().__init__(*args, **kwargs)
        self.cashback_rate = cashback_rate

    def pay(self, amount, mcc):
        self.account.balance -= amount
        cashback_amount = round((amount * self.cashback_rate), 2)
        self.account.cashback_balance += cashback_amount
        pay_transaction = Transaction(
            self.card_id,
            None,
            amount,
            TransactionType.PAY.value,
            mcc,
            CB_DEBIT_PAY_DESCRIPTION.format(amount=amount, mcc=mcc, card_id=self.card_id,
                                            cashback_amount=cashback_amount),
            next_timestamp_after(self.issue_date),
            cashback_amount
        )
        self.bank.transaction_log.append(pay_transaction)


class SavingCard(Card):
    def __init__(self, *args, interest_rate=SAVING_CARD_DEFAULT_INTEREST, **kwargs):
        super().__init__(*args, **kwargs)
        self.interest_rate = interest_rate

    def accrue_interest(self):
        account = self.account
        interest = round((account.balance * self.interest_rate), 2)
        self.account.balance += interest
        transaction = Transaction(
            from_card=None,
            to_card=self.card_id,
            amount=interest,
            type=TransactionType.INTEREST.value,
            mcc=None,
            description=SAVING_INTEREST_DESCRIPTION.format(interest=interest, card_id=self.card_id),
            timestamp=next_timestamp_after(self.issue_date),
            cashback=0
        )
        self.bank.transaction_log.append(transaction)


@dataclass
class Bank:
    name: str
    bic: str

    _user_seq: int = field(default_factory=lambda: _it.count(1), init=False)
    _account_seq: int = field(default_factory=lambda: _it.count(1), init=False)
    _card_seq: int = field(default_factory=lambda: _it.count(1), init=False)
    _pan_seq: int = field(default_factory=lambda: _it.count(1), init=False)

    customers: dict = field(default_factory=dict)
    accounts: dict = field(default_factory=dict)
    cards: dict = field(default_factory=dict)
    transaction_log: list = field(default_factory=list)

    def _next_account_number(self):
        prefix_left = ACCOUNT_TYPE_CODE + ACCOUNT_CURRENCY
        prefix_right = ACCOUNT_BRANCH
        bic_tail = self.bic[-3:]
        serial = f"{next(self._account_seq):07d}"

        for control_digit in range(10):
            candidate_account_number = prefix_left + str(control_digit) + prefix_right + serial
            digits = [int(d) for d in bic_tail + candidate_account_number]
            weights = [7, 1, 3] * 8
            weighted = [a * b for a, b in zip(digits, weights[:23])]
            control_sum = sum(x % 10 for x in weighted)
            if control_sum % 10 == 0:
                return candidate_account_number

    def _generate_pan(self, system):
        bin_code = BIN_BY_SYSTEM.get(
            system.upper(), BIN_BY_SYSTEM[DEFAULT_PAYMENT_SYSTEM]
        )
        seq = f"{next(self._pan_seq):09d}"
        partial = bin_code + seq
        check = self._luhn(partial)
        return partial + str(check)

    def _luhn(self, number15):
        digits = [int(d) for d in number15[::-1]]
        for i in range(1, len(digits), 2):
            doubled = digits[i] * 2
            digits[i] = doubled - 9 if doubled > 9 else doubled
        return (10 - sum(digits) % 10) % 10

    def apply_for_card(
            self,
            last_name,
            first_name,
            pin,
            phone,
            payment_system=DEFAULT_PAYMENT_SYSTEM,
            card_class: type = Card,
            **kwargs,
    ):
        user = None
        for customer in self.customers.values():
            if phone == customer.phone and last_name == customer.last_name and first_name == customer.first_name:
                user = customer
                break
        if user is None:
            user = User(last_name, first_name, pin, phone, next(self._user_seq))
            self.customers[user.user_id] = user
        account = Account(user, self._next_account_number())
        self.accounts[account.acc_id] = account
        user.accounts.append(account)
        card = card_class(
            account=account,
            card_id=next(self._card_seq),
            payment_system=payment_system,
            pan=self._generate_pan(payment_system),
            bank=self,
            **kwargs,
        )
        user.cards.append(card)
        self.cards[card.card_id] = card
        return card

    def get_global_history(self):
        history = list(TRANSACTION_HISTORY_HEADER)
        for t in sorted(self.transaction_log, key=lambda t: t.timestamp):
            history.append(t.to_csv())
        return history

    def issue_simple_debit_card(
            self, last_name, first_name, pin, phone, payment_system, **kwargs
    ):
        return self.apply_for_card(
            last_name,
            first_name,
            pin,
            phone,
            payment_system,
            card_class=SimpleDebitCard,
            **kwargs,
        )

    def issue_cashback_debit_card(
            self, last_name, first_name, pin, phone, payment_system, **kwargs
    ):
        return self.apply_for_card(
            last_name,
            first_name,
            pin,
            phone,
            payment_system,
            card_class=CashbackDebitCard,
            **kwargs,
        )

    def issue_saving_card(
            self, last_name, first_name, pin, phone, payment_system, **kwargs
    ):
        return self.apply_for_card(
            last_name,
            first_name,
            pin,
            phone,
            payment_system,
            card_class=SavingCard,
            **kwargs,
        )
