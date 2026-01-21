from __future__ import annotations

import csv
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable, Iterable, List, Sequence

import customtkinter as ctk
from tkinter import messagebox, ttk, filedialog

# Поддерживаемые поля входных данных.
REQUIRED_FIELDS = {"code", "name", "category", "quantity", "price"}

# Настройка темы CustomTkinter
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class DataFormatError(Exception):
    """Исключение при некорректном формате данных."""


class MissingFieldsError(DataFormatError):
    """Исключение при отсутствии обязательных полей."""


@dataclass
class DataRecord:
    code: str
    name: str
    category: str
    quantity: int
    price: float

    @property
    def total(self) -> float:
        return self.quantity * self.price


def _ensure_required_keys(data: dict) -> None:
    missing = REQUIRED_FIELDS.difference(data.keys())
    if missing:
        raise MissingFieldsError(f"Отсутствуют поля: {', '.join(sorted(missing))}")


def _parse_record(raw: dict) -> DataRecord:
    _ensure_required_keys(raw)
    try:
        quantity = int(raw["quantity"])
        price = float(raw["price"])
    except (TypeError, ValueError) as exc:
        raise DataFormatError(f"Неверные типы quantity/price: {exc}") from exc

    return DataRecord(
        code=str(raw["code"]),
        name=str(raw["name"]),
        category=str(raw["category"]),
        quantity=quantity,
        price=price,
    )


def load_from_csv(path: Path | str) -> List[DataRecord]:
    """
    Ожидаемый формат CSV:
    code,name,category,quantity,price
    PRD-001,Товар,Категория,10,99.90
    """
    file_path = Path(path)
    try:
        with file_path.open(encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            return [_parse_record(row) for row in reader]
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Файл не найден: {file_path}") from exc
    except csv.Error as exc:
        raise DataFormatError(f"Ошибка чтения CSV: {exc}") from exc


def load_from_json(path: Path | str) -> List[DataRecord]:
    """
    Ожидаемый формат JSON: список словарей с обязательными полями REQUIRED_FIELDS.
    """
    file_path = Path(path)
    try:
        with file_path.open(encoding="utf-8") as fh:
            payload = json.load(fh)
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Файл не найден: {file_path}") from exc
    except json.JSONDecodeError as exc:
        raise DataFormatError(f"Ошибка разбора JSON: {exc}") from exc

    if not isinstance(payload, list):
        raise DataFormatError("JSON должен содержать список объектов.")

    return [_parse_record(item) for item in payload]


def load_from_txt(path: Path | str, delimiter: str = "|") -> List[DataRecord]:
    """
    Ожидаемый формат TXT: первая строка — заголовок, далее строки с тем же числом полей.
    По умолчанию разделитель — символ '|'.
    Пример:
    code|name|category|quantity|price
    PRD-001|Товар|Категория|10|99.90
    """
    file_path = Path(path)
    try:
        with file_path.open(encoding="utf-8") as fh:
            lines = [line.strip() for line in fh if line.strip()]
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Файл не найден: {file_path}") from exc

    if not lines:
        return []

    header = lines[0].split(delimiter)
    if set(header) != REQUIRED_FIELDS:
        raise DataFormatError(
            f"Некорректный заголовок TXT: {header}. Ожидаются поля {sorted(REQUIRED_FIELDS)}"
        )

    records = []
    for line in lines[1:]:
        values = line.split(delimiter)
        if len(values) != len(header):
            raise DataFormatError(f"Строка не совпадает с заголовком: {line}")
        records.append(_parse_record(dict(zip(header, values))))
    return records


def filter_data(
    data: Iterable[DataRecord],
    predicate: Callable[[DataRecord], bool] | None = None,
    **criteria,
) -> List[DataRecord]:
    """
    Фильтрует данные по произвольной функции predicate или по равенству полей (criteria).
    Пример: filter_data(records, category="Audio", quantity=10)
    """
    if predicate is None:
        def predicate(record: DataRecord) -> bool:
            return all(getattr(record, key) == value for key, value in criteria.items())
    return [row for row in data if predicate(row)]


def sort_data(
    data: Sequence[DataRecord],
    field: str,
    reverse: bool = False,
) -> List[DataRecord]:
    if field not in REQUIRED_FIELDS and field != "total":
        raise ValueError(f"Поле '{field}' не поддерживается для сортировки.")
    return sorted(data, key=lambda rec: getattr(rec, field), reverse=reverse)


def aggregate(
    data: Iterable[DataRecord],
    field: str,
    op: str,
) -> float:
    """
    Выполняет агрегирование по числовому полю.
    op: sum | avg | count
    """
    if field not in {"quantity", "price", "total"}:
        raise ValueError("Агрегаты доступны для полей quantity, price или total.")

    values = [getattr(row, field) for row in data]
    if not values:
        return 0.0

    op = op.lower()
    if op == "sum":
        return float(sum(values))
    if op == "avg":
        return float(sum(values) / len(values))
    if op == "count":
        return float(len(values))
    raise ValueError("Поддерживаемые операции: sum, avg, count.")


def save_to_csv(data: Iterable[DataRecord], path: Path | str) -> Path:
    file_path = Path(path)
    with file_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=sorted(REQUIRED_FIELDS))
        writer.writeheader()
        for row in data:
            writer.writerow(asdict(row))
    return file_path


def save_to_json(data: Iterable[DataRecord], path: Path | str) -> Path:
    file_path = Path(path)
    with file_path.open("w", encoding="utf-8") as fh:
        json.dump([asdict(row) for row in data], fh, ensure_ascii=False, indent=2)
    return file_path


def save_to_txt(data: Iterable[DataRecord], path: Path | str, delimiter: str = "|") -> Path:
    """
    Сохраняет данные в TXT файл с указанным разделителем.
    По умолчанию используется разделитель '|'.
    """
    file_path = Path(path)
    with file_path.open("w", encoding="utf-8") as fh:
        # Записываем заголовок
        header = delimiter.join(sorted(REQUIRED_FIELDS))
        fh.write(header + "\n")
        # Записываем данные
        for row in data:
            record_dict = asdict(row)
            values = [str(record_dict[field]) for field in sorted(REQUIRED_FIELDS)]
            fh.write(delimiter.join(values) + "\n")
    return file_path


# ---- Интерфейс на CustomTkinter с ролями и сменой языка ----

TRANSLATIONS = {
    "ru": {
        "title": "Модуль обработки данных",
        "login": "Логин",
        "password": "Пароль",
        "sign_in": "Войти",
        "register": "Регистрация",
        "role": "Роль",
        "admin_panel": "Панель администратора",
        "user_list": "Пользователи",
        "add_user": "Добавить",
        "username": "Имя пользователя",
        "success": "Успешно",
        "error": "Ошибка",
        "data_ops": "Операции с данными",
        "load_sample": "Загрузить пример данных",
        "select_file": "Выбрать файл",
        "save_results": "Сохранить результаты",
        "file_selected": "Файл выбран",
        "results_saved": "Результаты сохранены",
        "password_too_short": "Пароль должен содержать не менее 4 символов",
        "sort": "Сортировка",
        "field": "Поле",
        "desc": "По убыванию",
        "aggregate": "Агрегаты",
        "sum_total": "Сумма total",
        "avg_price": "Средняя цена",
        "count": "Количество",
        "lang": "EN",
        "logout": "Выйти",
        "login_failed": "Неверный логин или пароль",
        "user_exists": "Пользователь уже существует",
        "registered": "Пользователь зарегистрирован",
        "access_denied": "Недостаточно прав",
        "data_loaded": "Данные загружены",
        "create_order": "Создать заказ",
        "order_code": "Код",
        "order_name": "Наименование",
        "order_category": "Категория",
        "order_quantity": "Количество",
        "order_price": "Цена",
        "order_created": "Заказ создан",
        "statistics": "Статистика",
        "view_only": "Только просмотр",
        "filter": "Фильтрация",
        "filter_field": "Поле фильтра",
        "filter_value": "Значение",
        "apply_filter": "Применить фильтр",
        "clear_filter": "Сбросить фильтр",
        "filtered": "Отфильтровано",
    },
    "en": {
        "title": "Data Processing Module",
        "login": "Login",
        "password": "Password",
        "sign_in": "Sign in",
        "register": "Register",
        "role": "Role",
        "admin_panel": "Admin panel",
        "user_list": "Users",
        "add_user": "Add",
        "username": "Username",
        "success": "Success",
        "error": "Error",
        "data_ops": "Data operations",
        "load_sample": "Load sample data",
        "select_file": "Select file",
        "save_results": "Save results",
        "file_selected": "File selected",
        "results_saved": "Results saved",
        "password_too_short": "Password must be at least 4 characters",
        "sort": "Sort",
        "field": "Field",
        "desc": "Descending",
        "aggregate": "Aggregates",
        "sum_total": "Total sum",
        "avg_price": "Average price",
        "count": "Count",
        "lang": "RU",
        "logout": "Logout",
        "login_failed": "Invalid login or password",
        "user_exists": "User already exists",
        "registered": "User registered",
        "access_denied": "Access denied",
        "data_loaded": "Data loaded",
        "create_order": "Create order",
        "order_code": "Code",
        "order_name": "Name",
        "order_category": "Category",
        "order_quantity": "Quantity",
        "order_price": "Price",
        "order_created": "Order created",
        "statistics": "Statistics",
        "view_only": "View only",
        "filter": "Filter",
        "filter_field": "Filter field",
        "filter_value": "Value",
        "apply_filter": "Apply filter",
        "clear_filter": "Clear filter",
        "filtered": "Filtered",
    },
}


@dataclass
class User:
    username: str
    password: str
    role: str  # admin, manager, purchaser


class UserStore:
    USERS_FILE = Path(__file__).parent / "users.json"

    def __init__(self) -> None:
        self.users: dict[str, User] = {}
        self._load_users()

    def _load_users(self) -> None:
        """Загружает пользователей из файла."""
        if self.USERS_FILE.exists():
            try:
                with self.USERS_FILE.open(encoding="utf-8") as f:
                    data = json.load(f)
                    for user_data in data:
                        user = User(**user_data)
                        self.users[user.username] = user
            except Exception:
                # Если ошибка загрузки, создаём админа по умолчанию
                pass
        
        # Если нет пользователей или нет админа, создаём админа по умолчанию
        if not self.users or "admin" not in self.users:
            self.users["admin"] = User(username="admin", password="admin", role="admin")
            self._save_users()

    def _save_users(self) -> None:
        """Сохраняет пользователей в файл."""
        try:
            users_data = [{"username": u.username, "password": u.password, "role": u.role} for u in self.users.values()]
            with self.USERS_FILE.open("w", encoding="utf-8") as f:
                json.dump(users_data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass  # Игнорируем ошибки сохранения

    def add_user(self, username: str, password: str, role: str) -> None:
        if username in self.users:
            raise ValueError("user_exists")
        if len(password) < 4:
            raise ValueError("password_too_short")
        self.users[username] = User(username=username, password=password, role=role)
        self._save_users()

    def authenticate(self, username: str, password: str) -> User | None:
        user = self.users.get(username)
        if user and user.password == password:
            return user
        return None

    def all_users(self) -> list[User]:
        return list(self.users.values())


class LoginWindow(ctk.CTk):
    def __init__(self, store: UserStore) -> None:
        super().__init__()
        self.store = store
        self.lang = "ru"
        self.user: User | None = None

        self.title(TRANSLATIONS[self.lang]["title"])
        self.geometry("400x300")
        self.resizable(False, False)
        # Обработка закрытия окна через крестик
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

        self._build_ui()
    
    def _on_closing(self) -> None:
        """Обработчик закрытия окна входа через крестик."""
        self.user = None
        self.destroy()

    def _t(self, key: str) -> str:
        return TRANSLATIONS[self.lang].get(key, key)

    def _switch_lang(self) -> None:
        self.lang = "en" if self.lang == "ru" else "ru"
        self._update_labels()

    def _build_ui(self) -> None:
        # Заголовок
        title_label = ctk.CTkLabel(
            self, text=self._t("title"), font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(pady=30)

        # Форма входа
        frame = ctk.CTkFrame(self)
        frame.pack(pady=20, padx=40, fill="both", expand=True)

        self.login_entry = ctk.CTkEntry(frame, placeholder_text=self._t("login"), width=250)
        self.login_entry.pack(pady=10, padx=20)

        self.password_entry = ctk.CTkEntry(
            frame, placeholder_text=self._t("password"), show="*", width=250
        )
        self.password_entry.pack(pady=10, padx=20)

        # Кнопки
        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(pady=10)

        self.login_btn = ctk.CTkButton(
            btn_frame, text=self._t("sign_in"), command=self._try_login, width=120
        )
        self.login_btn.pack(side="left", padx=5)

        self.register_btn = ctk.CTkButton(
            btn_frame, text=self._t("register"), command=self._open_register, width=120
        )
        self.register_btn.pack(side="left", padx=5)

        self.lang_btn = ctk.CTkButton(
            btn_frame, text=self._t("lang"), command=self._switch_lang, width=80, fg_color="gray"
        )
        self.lang_btn.pack(side="left", padx=5)

        # Enter для входа
        self.password_entry.bind("<Return>", lambda e: self._try_login())

    def _update_labels(self) -> None:
        self.title(self._t("title"))
        self.login_entry.configure(placeholder_text=self._t("login"))
        self.password_entry.configure(placeholder_text=self._t("password"))
        self.login_btn.configure(text=self._t("sign_in"))
        self.register_btn.configure(text=self._t("register"))
        self.lang_btn.configure(text=self._t("lang"))

    def _try_login(self) -> None:
        username = self.login_entry.get().strip()
        password = self.password_entry.get().strip()
        user = self.store.authenticate(username, password)
        if not user:
            messagebox.showerror(self._t("error"), self._t("login_failed"))
            return
        self.user = user
        self.destroy()

    def _open_register(self) -> None:
        dialog = ctk.CTkToplevel(self)
        dialog.title(self._t("register"))
        dialog.geometry("350x300")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        frame = ctk.CTkFrame(dialog)
        frame.pack(pady=20, padx=20, fill="both", expand=True)

        username_entry = ctk.CTkEntry(frame, placeholder_text=self._t("username"), width=250)
        username_entry.pack(pady=10, padx=20)

        password_entry = ctk.CTkEntry(
            frame, placeholder_text=self._t("password"), show="*", width=250
        )
        password_entry.pack(pady=10, padx=20)

        role_label = ctk.CTkLabel(frame, text=self._t("role"))
        role_label.pack(pady=5)

        role_combo = ctk.CTkComboBox(frame, values=["admin", "manager", "purchaser"], width=250)
        role_combo.set("purchaser")
        role_combo.pack(pady=10, padx=20)

        def submit() -> None:
            username = username_entry.get().strip()
            password = password_entry.get().strip()
            
            # Валидация пароля
            if len(password) < 4:
                messagebox.showerror(self._t("error"), self._t("password_too_short"))
                return
            
            try:
                self.store.add_user(
                    username,
                    password,
                    role_combo.get(),
                )
            except ValueError as e:
                error_msg = str(e)
                if error_msg == "user_exists":
                    messagebox.showerror(self._t("error"), self._t("user_exists"))
                else:
                    messagebox.showerror(self._t("error"), error_msg)
                return
            messagebox.showinfo(self._t("success"), self._t("registered"))
            dialog.destroy()

        submit_btn = ctk.CTkButton(frame, text=self._t("register"), command=submit, width=250)
        submit_btn.pack(pady=10)


class MainWindow(ctk.CTk):
    def __init__(self, user: User, store: UserStore, lang: str = "ru") -> None:
        super().__init__()
        self.current_user = user
        self.store = store
        self.lang = lang
        self.data: List[DataRecord] = []
        self.filtered_data: List[DataRecord] = []

        self.title(self._t("title"))
        self.geometry("1200x700")
        self._should_open_login = False
        # Обработка закрытия окна через крестик
        self.protocol("WM_DELETE_WINDOW", self._on_closing)
        self._build_ui()
    
    def _on_closing(self) -> None:
        """Обработчик закрытия окна через крестик."""
        self._should_open_login = False
        self.destroy()

    def _t(self, key: str) -> str:
        return TRANSLATIONS[self.lang].get(key, key)

    def _switch_lang(self) -> None:
        self.lang = "en" if self.lang == "ru" else "ru"
        self._update_labels()

    def _build_ui(self) -> None:
        # Верхняя панель
        top_frame = ctk.CTkFrame(self, fg_color="transparent")
        top_frame.pack(fill="x", padx=10, pady=10)

        user_label = ctk.CTkLabel(
            top_frame,
            text=f"{self._t('username')}: {self.current_user.username} | {self._t('role')}: {self.current_user.role}",
            font=ctk.CTkFont(size=14),
        )
        user_label.pack(side="left")

        self.lang_btn = ctk.CTkButton(
            top_frame, text=self._t("lang"), command=self._switch_lang, width=80, fg_color="gray"
        )
        self.lang_btn.pack(side="right", padx=5)

        self.logout_btn = ctk.CTkButton(
            top_frame, text=self._t("logout"), command=self._logout, width=100
        )
        self.logout_btn.pack(side="right", padx=5)

        # Основной контент
        main_frame = ctk.CTkScrollableFrame(self)
        main_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # Панель операций с данными
        ops_frame = ctk.CTkFrame(main_frame)
        ops_frame.pack(fill="x", pady=10, padx=10)

        ops_title = ctk.CTkLabel(
            ops_frame, text=self._t("data_ops"), font=ctk.CTkFont(size=16, weight="bold")
        )
        ops_title.pack(pady=10)

        # Загрузка файлов и операции
        row1 = ctk.CTkFrame(ops_frame, fg_color="transparent")
        row1.pack(fill="x", padx=10, pady=5)

        # Кнопка выбора файла - доступна всем
        self.select_file_btn = ctk.CTkButton(row1, text=self._t("select_file"), command=self._select_file)
        self.select_file_btn.pack(side="left", padx=5)

        # Кнопка сохранения - доступна админу и закупщику
        if self.current_user.role in ("admin", "purchaser"):
            self.save_btn = ctk.CTkButton(row1, text=self._t("save_results"), command=self._save_results)
            self.save_btn.pack(side="left", padx=5)

        # Кнопка создания заказа - только для закупщика
        if self.current_user.role == "purchaser":
            self.create_order_btn = ctk.CTkButton(row1, text=self._t("create_order"), command=self._create_order)
            self.create_order_btn.pack(side="left", padx=5)

        # Панель фильтрации - доступна всем
        filter_row = ctk.CTkFrame(ops_frame, fg_color="transparent")
        filter_row.pack(fill="x", padx=10, pady=5)

        filter_label = ctk.CTkLabel(filter_row, text=self._t("filter"))
        filter_label.pack(side="left", padx=5)

        self.filter_field_combo = ctk.CTkComboBox(
            filter_row, 
            values=["code", "name", "category", "quantity", "price"], 
            width=150
        )
        self.filter_field_combo.set("category")
        self.filter_field_combo.pack(side="left", padx=5)

        self.filter_value_entry = ctk.CTkEntry(filter_row, placeholder_text=self._t("filter_value"), width=200)
        self.filter_value_entry.pack(side="left", padx=5)

        self.apply_filter_btn = ctk.CTkButton(
            filter_row, text=self._t("apply_filter"), command=self._apply_filter, width=120
        )
        self.apply_filter_btn.pack(side="left", padx=5)

        self.clear_filter_btn = ctk.CTkButton(
            filter_row, text=self._t("clear_filter"), command=self._clear_filter, width=120, fg_color="gray"
        )
        self.clear_filter_btn.pack(side="left", padx=5)

        # Сортировка - доступна админу и менеджеру
        if self.current_user.role in ("admin", "manager"):
            row2 = ctk.CTkFrame(ops_frame, fg_color="transparent")
            row2.pack(fill="x", padx=10, pady=5)

            sort_label = ctk.CTkLabel(row2, text=self._t("sort"))
            sort_label.pack(side="left", padx=5)

            self.sort_field_combo = ctk.CTkComboBox(row2, values=["price", "quantity", "total"], width=150)
            self.sort_field_combo.set("price")
            self.sort_field_combo.pack(side="left", padx=5)

            self.sort_desc_check = ctk.CTkCheckBox(row2, text=self._t("desc"))
            self.sort_desc_check.pack(side="left", padx=10)

            self.sort_btn = ctk.CTkButton(row2, text=self._t("sort"), command=self._apply_sort, width=100)
            self.sort_btn.pack(side="left", padx=5)

        # Панель статистики/агрегатов - только для менеджера и админа
        if self.current_user.role in ("admin", "manager"):
            agg_frame = ctk.CTkFrame(main_frame)
            agg_frame.pack(fill="x", pady=10, padx=10)

            agg_title = ctk.CTkLabel(
                agg_frame, text=self._t("statistics"), font=ctk.CTkFont(size=16, weight="bold")
            )
            agg_title.pack(pady=10)

            agg_buttons = ctk.CTkFrame(agg_frame, fg_color="transparent")
            agg_buttons.pack(pady=10)

            self.sum_btn = ctk.CTkButton(
                agg_buttons, text=self._t("sum_total"), command=lambda: self._show_agg("total", "sum")
            )
            self.sum_btn.pack(side="left", padx=5)

            self.avg_btn = ctk.CTkButton(
                agg_buttons, text=self._t("avg_price"), command=lambda: self._show_agg("price", "avg")
            )
            self.avg_btn.pack(side="left", padx=5)

            self.count_btn = ctk.CTkButton(
                agg_buttons, text=self._t("count"), command=lambda: self._show_agg("quantity", "count")
            )
            self.count_btn.pack(side="left", padx=5)

        # Таблица
        table_frame = ctk.CTkFrame(main_frame)
        table_frame.pack(fill="both", expand=True, pady=10, padx=10)

        # Используем стандартный Treeview для таблицы
        self.tree = ttk.Treeview(
            table_frame,
            columns=("code", "name", "category", "quantity", "price", "total"),
            show="headings",
            height=15,
        )

        # Настройка колонок
        self.tree.heading("code", text="code")
        self.tree.heading("name", text="name")
        self.tree.heading("category", text="category")
        self.tree.heading("quantity", text="quantity")
        self.tree.heading("price", text="price")
        self.tree.heading("total", text="total")

        for col in ("code", "name", "category", "quantity", "price", "total"):
            self.tree.column(col, width=150, anchor="center")

        # Скроллбар для таблицы
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Панель администратора
        admin_frame = ctk.CTkFrame(main_frame)
        admin_frame.pack(fill="x", pady=10, padx=10)

        admin_title = ctk.CTkLabel(
            admin_frame, text=self._t("admin_panel"), font=ctk.CTkFont(size=16, weight="bold")
        )
        admin_title.pack(pady=10)

        admin_content = ctk.CTkFrame(admin_frame, fg_color="transparent")
        admin_content.pack(fill="x", padx=10, pady=10)

        # Список пользователей
        user_list_frame = ctk.CTkFrame(admin_content)
        user_list_frame.pack(side="left", fill="both", expand=True, padx=5)

        user_list_label = ctk.CTkLabel(user_list_frame, text=self._t("user_list"))
        user_list_label.pack(pady=5)

        self.user_listbox = ctk.CTkTextbox(user_list_frame, height=100, width=300)
        self.user_listbox.pack(pady=5, padx=10, fill="both", expand=True)

        # Форма добавления пользователя
        add_user_frame = ctk.CTkFrame(admin_content)
        add_user_frame.pack(side="left", fill="x", padx=5)

        self.new_user_entry = ctk.CTkEntry(add_user_frame, placeholder_text=self._t("username"), width=200)
        self.new_user_entry.pack(pady=5, padx=10)

        self.new_pass_entry = ctk.CTkEntry(
            add_user_frame, placeholder_text=self._t("password"), show="*", width=200
        )
        self.new_pass_entry.pack(pady=5, padx=10)

        self.new_role_combo = ctk.CTkComboBox(
            add_user_frame, values=["admin", "manager", "purchaser"], width=200
        )
        self.new_role_combo.set("purchaser")
        self.new_role_combo.pack(pady=5, padx=10)

        self.add_user_btn = ctk.CTkButton(
            add_user_frame, text=self._t("add_user"), command=self._add_user, width=200
        )
        self.add_user_btn.pack(pady=5, padx=10)

        # Отключение панели администратора для не-админов
        if self.current_user.role != "admin":
            # Скрываем панель администратора для не-админов
            admin_frame.pack_forget()

        # Статус-бар
        self.status_label = ctk.CTkLabel(self, text="", anchor="w")
        self.status_label.pack(fill="x", padx=10, pady=5)

        self._refresh_users()

    def _update_labels(self) -> None:
        self.title(self._t("title"))
        self.lang_btn.configure(text=self._t("lang"))
        self.logout_btn.configure(text=self._t("logout"))
        # Обновление всех текстовых элементов
        self.select_file_btn.configure(text=self._t("select_file"))
        if hasattr(self, "save_btn"):
            self.save_btn.configure(text=self._t("save_results"))
        if hasattr(self, "create_order_btn"):
            self.create_order_btn.configure(text=self._t("create_order"))
        if hasattr(self, "apply_filter_btn"):
            self.apply_filter_btn.configure(text=self._t("apply_filter"))
        if hasattr(self, "clear_filter_btn"):
            self.clear_filter_btn.configure(text=self._t("clear_filter"))
        if hasattr(self, "filter_value_entry"):
            self.filter_value_entry.configure(placeholder_text=self._t("filter_value"))
        if hasattr(self, "sort_btn"):
            self.sort_btn.configure(text=self._t("sort"))
        if hasattr(self, "sort_desc_check"):
            self.sort_desc_check.configure(text=self._t("desc"))
        if hasattr(self, "sum_btn"):
            self.sum_btn.configure(text=self._t("sum_total"))
        if hasattr(self, "avg_btn"):
            self.avg_btn.configure(text=self._t("avg_price"))
        if hasattr(self, "count_btn"):
            self.count_btn.configure(text=self._t("count"))
        if hasattr(self, "add_user_btn"):
            self.add_user_btn.configure(text=self._t("add_user"))
        if hasattr(self, "new_user_entry"):
            self.new_user_entry.configure(placeholder_text=self._t("username"))
        if hasattr(self, "new_pass_entry"):
            self.new_pass_entry.configure(placeholder_text=self._t("password"))

    def _set_status(self, text: str) -> None:
        self.status_label.configure(text=text)

    def _logout(self) -> None:
        """Выход из профиля и возврат к экрану входа."""
        # Сохраняем ссылку на store
        store = self.store
        # Устанавливаем флаг для открытия окна логина при закрытии
        self._should_open_login = True
        # Закрываем текущее окно
        self.destroy()

    # ----- Работа с данными -----
    def _select_file(self) -> None:
        file_path = filedialog.askopenfilename(
            title=self._t("select_file"),
            filetypes=[
                ("CSV files", "*.csv"),
                ("JSON files", "*.json"),
                ("TXT files", "*.txt"),
                ("All files", "*.*"),
            ],
        )
        if not file_path:
            return

        try:
            path = Path(file_path)
            if path.suffix.lower() == ".csv":
                self.data = load_from_csv(path)
            elif path.suffix.lower() == ".json":
                self.data = load_from_json(path)
            elif path.suffix.lower() == ".txt":
                self.data = load_from_txt(path)
            else:
                messagebox.showerror(self._t("error"), "Неподдерживаемый формат файла")
                return

            self.filtered_data = list(self.data)
            self._populate_table(self.filtered_data)
            self._set_status(self._t("file_selected"))
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))

    def _save_results(self) -> None:
        if not self.filtered_data:
            messagebox.showwarning(self._t("error"), "Нет данных для сохранения")
            return

        file_path = filedialog.asksaveasfilename(
            title=self._t("save_results"),
            defaultextension=".csv",
            filetypes=[
                ("CSV files", "*.csv"),
                ("JSON files", "*.json"),
                ("TXT files", "*.txt"),
                ("All files", "*.*"),
            ],
        )
        if not file_path:
            return

        try:
            path = Path(file_path)
            if path.suffix.lower() == ".json":
                save_to_json(self.filtered_data, path)
            elif path.suffix.lower() == ".txt":
                save_to_txt(self.filtered_data, path)
            else:
                save_to_csv(self.filtered_data, path)
            self._set_status(self._t("results_saved"))
            messagebox.showinfo(self._t("success"), self._t("results_saved"))
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))

    def _apply_filter(self) -> None:
        """Применение фильтра к данным."""
        if not self.data:
            messagebox.showwarning(self._t("error"), "Нет данных для фильтрации")
            return

        field = self.filter_field_combo.get()
        value = self.filter_value_entry.get().strip()

        if not value:
            messagebox.showwarning(self._t("error"), "Введите значение для фильтрации")
            return

        try:
            # Попытка преобразовать значение в число для числовых полей
            if field in ("quantity", "price"):
                try:
                    if "." in value:
                        filter_value = float(value)
                    else:
                        filter_value = int(value)
                except ValueError:
                    filter_value = value
            else:
                filter_value = value

            # Применяем фильтрацию
            self.filtered_data = filter_data(self.data, **{field: filter_value})
            self._populate_table(self.filtered_data)
            self._set_status(f"{self._t('filtered')}: {len(self.filtered_data)} из {len(self.data)}")
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))

    def _clear_filter(self) -> None:
        """Сброс фильтра и отображение всех данных."""
        if not self.data:
            return
        self.filtered_data = list(self.data)
        self.filter_value_entry.delete(0, "end")
        self._populate_table(self.filtered_data)
        self._set_status("")

    def _create_order(self) -> None:
        """Создание нового заказа (для закупщика)."""
        dialog = ctk.CTkToplevel(self)
        dialog.title(self._t("create_order"))
        dialog.geometry("400x350")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        frame = ctk.CTkFrame(dialog)
        frame.pack(pady=20, padx=20, fill="both", expand=True)

        code_entry = ctk.CTkEntry(frame, placeholder_text=self._t("order_code"), width=300)
        code_entry.pack(pady=10, padx=20)

        name_entry = ctk.CTkEntry(frame, placeholder_text=self._t("order_name"), width=300)
        name_entry.pack(pady=10, padx=20)

        category_entry = ctk.CTkEntry(frame, placeholder_text=self._t("order_category"), width=300)
        category_entry.pack(pady=10, padx=20)

        quantity_entry = ctk.CTkEntry(frame, placeholder_text=self._t("order_quantity"), width=300)
        quantity_entry.pack(pady=10, padx=20)

        price_entry = ctk.CTkEntry(frame, placeholder_text=self._t("order_price"), width=300)
        price_entry.pack(pady=10, padx=20)

        def submit() -> None:
            try:
                code = code_entry.get().strip()
                name = name_entry.get().strip()
                category = category_entry.get().strip()
                quantity = int(quantity_entry.get().strip())
                price = float(price_entry.get().strip())

                if not all([code, name, category]):
                    messagebox.showerror(self._t("error"), "Заполните все поля")
                    return

                new_record = DataRecord(
                    code=code,
                    name=name,
                    category=category,
                    quantity=quantity,
                    price=price,
                )

                # Добавляем в данные
                self.data.append(new_record)
                self.filtered_data = list(self.data)
                self._populate_table(self.filtered_data)
                self._set_status(self._t("order_created"))
                messagebox.showinfo(self._t("success"), self._t("order_created"))
                dialog.destroy()
            except ValueError:
                messagebox.showerror(self._t("error"), "Неверный формат количества или цены")
            except Exception as e:
                messagebox.showerror(self._t("error"), str(e))

        submit_btn = ctk.CTkButton(frame, text=self._t("create_order"), command=submit, width=300)
        submit_btn.pack(pady=10)

    def _apply_sort(self) -> None:
        field = self.sort_field_combo.get()
        reverse = self.sort_desc_check.get()
        self.filtered_data = sort_data(self.filtered_data or self.data, field=field, reverse=reverse)
        self._populate_table(self.filtered_data)

    def _show_agg(self, field: str, op: str) -> None:
        value = aggregate(self.filtered_data or self.data, field=field, op=op)
        messagebox.showinfo(self._t("aggregate"), f"{op} {field} = {value:.2f}")

    def _populate_table(self, rows: Iterable[DataRecord]) -> None:
        # Очистка таблицы
        for item in self.tree.get_children():
            self.tree.delete(item)

        # Заполнение
        for rec in rows:
            self.tree.insert(
                "",
                "end",
                values=(
                    rec.code,
                    rec.name,
                    rec.category,
                    rec.quantity,
                    f"{rec.price:.2f}",
                    f"{rec.total:.2f}",
                ),
            )

    # ----- Админ -----
    def _refresh_users(self) -> None:
        if not hasattr(self, "user_listbox"):
            return
        self.user_listbox.delete("1.0", "end")
        for user in self.store.all_users():
            self.user_listbox.insert("end", f"{user.username} ({user.role})\n")

    def _add_user(self) -> None:
        if self.current_user.role != "admin":
            messagebox.showerror(self._t("error"), self._t("access_denied"))
            return
        
        password = self.new_pass_entry.get().strip()
        if len(password) < 4:
            messagebox.showerror(self._t("error"), self._t("password_too_short"))
            return
        
        try:
            self.store.add_user(
                self.new_user_entry.get().strip(),
                password,
                self.new_role_combo.get(),
            )
        except ValueError as e:
            error_msg = str(e)
            if error_msg == "user_exists":
                messagebox.showerror(self._t("error"), self._t("user_exists"))
            elif error_msg == "password_too_short":
                messagebox.showerror(self._t("error"), self._t("password_too_short"))
            else:
                messagebox.showerror(self._t("error"), error_msg)
            return
        self._refresh_users()
        messagebox.showinfo(self._t("success"), self._t("registered"))
        self.new_user_entry.delete(0, "end")
        self.new_pass_entry.delete(0, "end")


if __name__ == "__main__":
    store = UserStore()
    
    # Главный цикл приложения
    while True:
        login = LoginWindow(store)
        login.mainloop()
        
        # Если пользователь не вошёл или закрыл окно входа, выходим из цикла
        if login.user is None:
            break
        
        # Открываем главное окно
        main = MainWindow(login.user, store, lang=login.lang)
        main.mainloop()
        
        # Если пользователь вышел из профиля, цикл продолжается и открывается новое окно входа
        # Если пользователь закрыл приложение (не через кнопку выхода), выходим из цикла
        if not main._should_open_login:
            break
