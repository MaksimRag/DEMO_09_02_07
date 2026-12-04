from pathlib import Path
from datetime import date, timedelta
from functools import partial
from multiprocessing import freeze_support
import sys
from peewee import SqliteDatabase
from playhouse.dataset import DataSet
from nicegui import ui

assets = Path(__file__).parent / 'data'
root = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).parent
if not (root / 'shop.db').is_file():
    raise FileNotFoundError('Поместите shop.db рядом с приложением')
connection = SqliteDatabase(str(root / 'shop.db'), pragmas={'foreign_keys': 1})
db = DataSet(connection)

def get(table, **where):
    return db[table].find_one(**where)

def rows(table, **where):
    return list(db[table].find(**where))

def money(value):
    return f'{value / 100:.2f} ₽'

def products():
    end = date.today().replace(day=1)
    start = (end - timedelta(days=1)).replace(day=1)
    recent = {o['id'] for o in rows('orders') if start.isoformat() <= o['order_date'] < end.isoformat()}
    sold = {i['stock_id'] for i in rows('order_items') if i['order_id'] in recent}
    result = rows('products')
    for p in result:
        stock = rows('stock', product_id=p['id'])
        p['available'] = sum(s['quantity'] for s in stock)
        p['category'] = get('categories', id=p['category_id'])['name']
        p['maker'] = get('manufacturers', id=p['manufacturer_id'])['name']
        p['sale'] = p['price'] if any(s['id'] in sold for s in stock) else (p['price'] * 75 + 50) // 100
    return result

def card(title, lines, image, price, quantity, color='white', action=None):
    with ui.card().classes('w-full').style(f'background-color:{color}') as box, ui.row().classes('w-full items-center'):
        ui.image(str(image)).classes('w-32').props('fit=contain')
        with ui.column().classes('grow'):
            ui.label(title).classes('font-bold')
            for line in lines:
                ui.label(line)
        ui.label(price)
        ui.label(quantity)
    if action:
        box.on('click', lambda: action())

def product_card(p, action=None, extra=()):
    image = assets / 'Images' / (p['image'] or '')
    price = money(p['sale']) + (f" (−25%, было {money(p['price'])})" if p['sale'] != p['price'] else '')
    stock = 'много' if p['available'] > 5 else 'мало'
    lines = [p['category'], p['composition'], *extra]
    card(p['maker'] + ' | ' + p['name'], lines, image if image.is_file() else assets / 'picture.png', price, 'Количество: ' + stock, '#ff8080' if p['available'] <= 3 else 'white', action)
def fio(user):
    return f"{user['surname']} {user['first_name']} {user['patronymic']}"
def sizes(pid):
    result = rows('stock', product_id=pid)
    for s in result:
        s['size'] = get('sizes', id=s['size_id'])['value']
    return sorted(result, key=lambda s: s['size'])
def change_stock(sid, delta):
    stock = get('stock', id=sid)
    if not stock or stock['quantity'] + delta < 0:
        raise ValueError('Недостаточно товара: уменьшите количество')
    db['stock'].update(id=sid, quantity=stock['quantity'] + delta, columns=['id'])

def place_order(user, client, basket):
    if not user or (client != user['id'] and user['role'] not in ('Администратор', 'Менеджер')):
        raise ValueError('Нет права оформлять заказ за другого пользователя')
    if not basket or not get('users', id=client):
        raise ValueError('Выберите клиента и добавьте товар')
    # Одна транзакция: заказ, позиции и остатки сохраняются вместе.
    with connection.atomic('IMMEDIATE'):
        prices = {p['id']: p['sale'] for p in products()}
        oid = db['orders'].insert(user_id=client, order_date=date.today().isoformat())
        for sid, qty in basket.items():
            if not qty or qty < 1 or int(qty) != qty:
                raise ValueError('Введите целое положительное количество')
            change_stock(sid, -qty)
            pid = get('stock', id=sid)['product_id']
            db['order_items'].insert(order_id=oid, stock_id=sid, quantity=qty, unit_price=prices[pid])
    return oid

def item_rows(items):
    catalog = {p['id']: p for p in products()}
    result = []
    for i in items:
        s = get('stock', id=i['stock_id'])
        p = catalog[s['product_id']]
        price = i.get('unit_price', p['sale'])
        result.append(dict(id=i.get('id', s['id']), stock_id=s['id'], model=p['maker']+' | '+p['name'], size=get('sizes', id=s['size_id'])['value'], quantity=i['quantity'], price=money(price), amount=money(price*i['quantity']), total=price*i['quantity']))
    return result
def delete_order(user, oid, iid=None):
    if not user or user['role'] not in ('Администратор', 'Менеджер') or (iid is not None and user['role'] != 'Администратор'):
        raise ValueError('Нет права на удаление')
    with connection.atomic('IMMEDIATE'):
        items = rows('order_items', order_id=oid) if iid is None else rows('order_items', id=iid, order_id=oid)
        if not items:
            raise ValueError('Заказ или позиция уже удалены')
        for i in items:
            change_stock(i['stock_id'], i['quantity'])
            db['order_items'].delete(id=i['id'])
        if not get('order_items', order_id=oid):
            db['orders'].delete(id=oid)
def change_date(user, oid, value):
    if not user or user['role'] != 'Администратор':
        raise ValueError('Нет права на изменение даты')
    if not value:
        raise ValueError('Укажите дату заказа')
    db['orders'].update(id=oid, order_date=date.fromisoformat(value).isoformat(), columns=['id'])
@ui.page('/')
def page():
    ui.colors(primary='#70B2AF', secondary='#D2F6E7')
    ui.add_css('body, .q-field, .q-btn {font-family: Calibri, Arial, sans-serif;}')
    with ui.header().style('background-color:#D2F6E7;color:black'):
        ui.image(str(assets / 'logo.png')).classes('w-24')
        ui.label('Чудо Обувь').classes('grow text-xl')
        identity = ui.label('Гость')
    user = None
    basket = {}
    staff = ('Администратор', 'Менеджер')
    client_id = None
    @ui.refreshable
    def screen(view):
        with ui.column().classes('w-full'):
            view()

    def heading(title, back=None):
        ui.page_title(title)
        ui.label(title).classes('text-xl')
        if back:
            ui.button('Назад', on_click=lambda: screen.refresh(back))
    dialogs = ui.column()

    def message(title, text, icon, action=None):
        with dialogs, ui.dialog() as dialog, ui.card():
            ui.icon(icon)
            ui.label(title)
            ui.label(str(text))
            if action:
                def confirm():
                    dialog.close()
                    action()
                ui.button('Подтвердить', on_click=confirm)
            ui.button('Отмена' if action else 'Закрыть', on_click=dialog.close)
        dialog.open()

    def button(text, action, target=None, warning=None, info=None):
        def execute():
            try:
                action()
                if target:
                    screen.refresh(target)
                if info:
                    message('Информация', info, 'info')
            except Exception as error:
                message('Ошибка', f'{error}. Проверьте данные и повторите действие.', 'error')
        return ui.button(text, on_click=lambda: message('Предупреждение', warning, 'warning', execute) if warning else execute())

    def auth():
        heading('Вход', catalog)
        field = ui.input('Логин')
        def login():
            nonlocal user
            found = get('users', login=(field.value or '').strip())
            if not found:
                raise ValueError('Логин не найден. Проверьте и повторите ввод.')
            user = dict(found, role=get('roles', id=found['role_id'])['name'])
            identity.set_text(fio(user))
        button('Войти', login, catalog)

    def logout():
        nonlocal user, client_id
        user = None
        identity.set_text('Гость')
        basket.clear()
        client_id = None
    def catalog():
        heading('Каталог товаров')
        if user:
            with ui.row():
                button('Выйти', logout, catalog, 'Выйти и очистить корзину?' if basket else None)
                ui.button(f'Корзина ({sum(basket.values())})', on_click=lambda: screen.refresh(order))
                if user['role'] in staff:
                    ui.button('Заказы', on_click=lambda: screen.refresh(orders))
        else:
            ui.button('Войти', on_click=lambda: screen.refresh(auth))
        if user:
            with ui.row():
                search = ui.input('Поиск', on_change=lambda: cards.refresh())
                category = ui.select(['Все категории'] + [c['name'] for c in rows('categories')], value='Все категории', label='Категория', on_change=lambda: cards.refresh())
                sort = ui.select(['Без сортировки', 'По возрастанию', 'По убыванию'], value='Без сортировки', label='Цена', on_change=lambda: cards.refresh())
        @ui.refreshable
        def cards():
            items = products()
            if user:
                text = (search.value or '').lower()
                items = [p for p in items if text in (p['name'] + ' ' + p['description']).lower() and (category.value == 'Все категории' or p['category'] == category.value)]
                if sort.value != 'Без сортировки':
                    items.sort(key=lambda p: p['sale'], reverse=sort.value == 'По убыванию')
            for p in items:
                product_card(p, partial(screen.refresh, partial(detail, p['id'])) if user else None)
        cards()
    def detail(pid):
        heading('Просмотр товара', catalog)
        p = next(p for p in products() if p['id'] == pid)
        stock = sizes(pid)
        for s in stock:
            s['quantity'] -= basket.get(s['id'], 0)
        available = [s for s in stock if s['quantity'] > 0]
        product_card(p, extra=[p['description'], 'Размеры: ' + ', '.join(str(s['size']) for s in stock), 'В наличии: ' + ', '.join(str(s['size']) for s in available)])
        options = {s['id']: f"{s['size']:g} (осталось {s['quantity']})" for s in available}
        if options:
            size = ui.select(options, value=next(iter(options)), label='Размер')
            amount = ui.number('Количество', value=1, min=1, step=1)
            button('Добавить в заказ', lambda: quantity(size.value, amount.value, True), catalog)
        else:
            ui.label('Нет доступных размеров')
    def quantity(sid, value, add=False):
        if value is None or value < 1 or int(value) != value:
            raise ValueError('Введите целое положительное количество')
        qty = int(value) + (basket.get(sid, 0) if add else 0)
        if qty > get('stock', id=sid)['quantity']:
            raise ValueError('Недостаточно товара. Уменьшите количество.')
        basket[sid] = qty

    def choose_client(e):
        nonlocal client_id
        client_id = e.value

    def order(oid=None):
        new = oid is None
        heading('Корзина' if new else f'Заказ №{oid}', catalog if new else orders)
        if new:
            if user['role'] in staff:
                client = ui.select({u['id']: fio(u) for u in rows('users')}, value=client_id or user['id'], label='Клиент', on_change=choose_client)
            items = [dict(stock_id=sid, quantity=qty) for sid, qty in basket.items()]
        else:
            if user['role'] not in staff:
                return
            saved = get('orders', id=oid)
            ui.label(fio(get('users', id=saved['user_id'])) + ' | ' + saved['order_date'])
            items = rows('order_items', order_id=oid)
        items = item_rows(items)
        labels = dict(model='Модель', size='Размер', quantity='Количество', price='Цена', amount='Сумма')
        columns = [{'name': k, 'label': v, 'field': k} for k, v in labels.items()]
        table = ui.table(columns=columns, rows=items, row_key='id', selection='single')
        ui.label('Итого: ' + money(sum(i['total'] for i in items)))
        def selected():
            if not table.selected:
                raise ValueError('Выберите строку таблицы')
            return table.selected[0]
        if new:
            amount = ui.number('Новое количество', value=1, min=1, step=1)
            button('Изменить', lambda: quantity(selected()['stock_id'], amount.value), order)
            button('Удалить позицию', lambda: basket.pop(selected()['stock_id']), order, 'Удалить позицию?')
            def checkout():
                place_order(user, client.value if user['role'] in staff else user['id'], basket)
                basket.clear()
            button('Подтвердить заказ', checkout, orders if user['role'] in staff else catalog, 'Оформить заказ?', 'Заказ оформлен').set_enabled(bool(basket))
            button('Отказаться', basket.clear, catalog, 'Очистить корзину?')
        elif user['role'] == 'Администратор':
            field = ui.input('Дата', value=saved['order_date']).props('type=date')
            button('Сохранить дату', lambda: change_date(user, oid, field.value), partial(order, oid))
            button('Удалить позицию', lambda: delete_order(user, oid, selected()['id']), orders, 'Удалить позицию?', 'Позиция удалена')
    def orders():
        heading('Заказы', catalog)
        if user['role'] not in staff:
            return
        button('Добавить заказ', basket.clear, catalog, 'Очистить текущую корзину?' if basket else None)
        for o in sorted(rows('orders'), key=lambda o: (o['order_date'], o['id']), reverse=True):
            with ui.row().classes('items-center'):
                ui.label(f"№{o['id']} | {o['order_date']} | " + fio(get('users', id=o['user_id'])))
                ui.button('Состав', on_click=lambda oid=o['id']: screen.refresh(partial(order, oid)))
                button('Удалить', partial(delete_order, user, o['id']), orders, 'Удалить заказ?', 'Заказ удалён')
    screen(catalog)


if __name__ == '__main__':
    freeze_support()
    ui.run(title='Чудо Обувь', favicon=str(assets / 'logo.ico'), reload=False, host='127.0.0.1')
