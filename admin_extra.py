
"""Velto.Shop admin panel: static files + extra admin API (all /api/admin/x/* require ADMIN_IDS)."""
import os
import asyncio
import mimetypes
from urllib.parse import quote
from datetime import datetime, timedelta

from aiohttp import web
from miniapp import conn, ADMIN_IDS, product_dict

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'admin_panel')
FILES = {
    '': 'index.html',
    'index.html': 'index.html',
    'admin.css': 'admin.css',
    'admin.js': 'admin.js'
}


@web.middleware
async def static_mw(request, handler):
    # Static page contains no secrets. API authorization is handled by the main auth middleware.
    p = request.path
    if request.method == 'GET' and (p == '/admin' or p.startswith('/admin/')):
        name = FILES.get(p[6:].strip('/'))
        if not name:
            raise web.HTTPNotFound()
        path = os.path.join(DIR, name)
        if not os.path.isfile(path):
            raise web.HTTPNotFound()
        return web.FileResponse(
            path,
            headers={'Cache-Control': 'no-cache'}
        )
    return await handler(request)


def adm(request):
    user = request.get('tg_user') or {}
    if not isinstance(user, dict) or user.get('id') not in ADMIN_IDS:
        raise web.HTTPForbidden(text='Admin only')


def stage(s):
    t = (s or '').lower()
    if t == 'pending' or 'ожидает' in t:
        return 'wait'
    if 'проверка' in t:
        return 'review'
    if t == 'paid' or 'оплач' in t or 'подтвержд' in t:
        return 'paid'
    if 'обработ' in t:
        return 'work'
    if t == 'sent' or 'отправ' in t:
        return 'sent'
    if t == 'delivered' or 'достав' in t:
        return 'done'
    if t == 'cancelled' or 'отмен' in t:
        return 'cancel'
    return 'other'


def cstage(s):
    t = (s or '').lower()
    if not t or t == 'not_set':
        return 'none'
    if 'ожидает' in t:
        return 'wait'
    if 'проверка' in t:
        return 'review'
    if 'оплач' in t or 'подтвержд' in t or t == 'paid':
        return 'paid'
    return 'other'


def od(r):
    d = dict(r)
    d['stage'] = stage(d.get('status'))
    d['cstage'] = cstage(d.get('cargo_status'))
    return d


async def stats(request):
    adm(request)
    with conn() as c:
        rows = c.execute(
            'SELECT id,customer_name,total,status,cargo_status,payment_method,created_at '
            'FROM orders ORDER BY id DESC'
        ).fetchall()
        pr = c.execute(
            'SELECT COUNT(*) n, SUM(stock<=3) low FROM products WHERE active=1'
        ).fetchone()

    now = datetime.utcnow()
    new = wait = s_all = s_paid = 0

    for r in rows:
        st = stage(r['status'])
        if st == 'cancel':
            continue

        t = r['total'] or 0
        s_all += t

        if st in ('paid', 'work', 'sent', 'done'):
            s_paid += t

        if st in ('wait', 'review') or cstage(r['cargo_status']) in ('wait', 'review'):
            wait += 1

        try:
            created = datetime.fromisoformat(
                (r['created_at'] or '').replace(' ', 'T')
            )
            if now - created < timedelta(hours=24):
                new += 1
        except (ValueError, TypeError):
            pass

    return web.json_response({
        'orders': len(rows),
        'new': new,
        'waiting': wait,
        'sum_all': s_all,
        'sum_paid': s_paid,
        'products': pr['n'] or 0,
        'low': pr['low'] or 0,
        'recent': [od(r) for r in rows[:5]]
    })


async def orders(request):
    adm(request)
    with conn() as c:
        rows = c.execute(
            "SELECT id,user_id,customer_name,phone,address,total,items,status,payment_method,"
            "COALESCE(cargo_amount,0) cargo_amount,cargo_status,created_at,"
            "COALESCE(receipt_id,'')!='' has_receipt,"
            "COALESCE(cargo_receipt_id,'')!='' has_cargo_receipt "
            "FROM orders ORDER BY id DESC LIMIT 500"
        ).fetchall()

    return web.json_response([od(r) for r in rows])


async def receipt(request):
    adm(request)

    try:
        oid = int(request.match_info['oid'])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text='Некорректный номер заказа')

    col = {
        'goods': 'receipt_id',
        'cargo': 'cargo_receipt_id'
    }.get(request.match_info['kind'])

    if not col:
        raise web.HTTPNotFound()

    with conn() as c:
        r = c.execute(
            f'SELECT {col} f FROM orders WHERE id=?',
            (oid,)
        ).fetchone()

    if not r or not r['f']:
        raise web.HTTPNotFound(text='Чека нет')

    from app_bot import bot

    try:
        info = await bot.get_file(r['f'])
        data = await bot.download_file(info.file_path)
        data = data.read()

    except Exception:
        raise web.HTTPBadGateway(text='Telegram не отдал чек')

    filename = os.path.basename(info.file_path or '') or f'receipt_{oid}'
    mime = mimetypes.guess_type(filename)[0] or 'application/octet-stream'

    return web.Response(
        body=data,
        content_type=mime,
        headers={
            'Cache-Control': 'private,max-age=300',
            'Content-Disposition': (
                f"inline; filename*=UTF-8''{quote(filename)}"
            )
        }
    )


async def order_update(request):
    adm(request)

    try:
        d = await request.json()
    except Exception:
        raise web.HTTPBadRequest(text='Некорректный JSON')

    if not isinstance(d, dict):
        raise web.HTTPBadRequest(text='Некорректные данные заказа')

    try:
        oid = int(d.get('order_id', 0))
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text='Некорректный номер заказа')

    if oid <= 0:
        raise web.HTTPBadRequest(text='Некорректный номер заказа')

    st = str(d.get('status') or '')[:80]
    cs = str(d.get('cargo_status') or '')[:80]
    ca = d.get('cargo_amount')

    if ca is not None:
        try:
            ca = int(ca)
            if ca < 0:
                raise ValueError
        except (ValueError, TypeError):
            raise web.HTTPBadRequest(
                text='Сумма карго должна быть неотрицательным числом'
            )

    msgs = []

    with conn() as c:
        r = c.execute(
            'SELECT user_id,cargo_amount,cargo_status FROM orders WHERE id=?',
            (oid,)
        ).fetchone()

        if not r:
            raise web.HTTPNotFound(text='Заказ не найден')

        if ca is not None:
            old_amount = int(r['cargo_amount'] or 0)
            amount_changed = ca != old_amount

            if amount_changed:
                # A changed cargo amount requires a new payment.
                c.execute(
                    "UPDATE orders SET cargo_amount=?,cargo_status=? WHERE id=?",
                    (ca, 'Ожидает оплаты карго', oid)
                )
            else:
                # Keep the existing cargo payment status if the amount is unchanged.
                c.execute(
                    'UPDATE orders SET cargo_amount=? WHERE id=?',
                    (ca, oid)
                )

            msgs.append(f'Стоимость карго: {ca:,} сум')

        if st:
            c.execute(
                'UPDATE orders SET status=? WHERE id=?',
                (st, oid)
            )
            msgs.append(f'Статус: {st}')

        if cs:
            c.execute(
                'UPDATE orders SET cargo_status=? WHERE id=?',
                (cs, oid)
            )
            msgs.append(f'Статус карго: {cs}')

    if msgs:
        from app_bot import bot
        try:
            await bot.send_message(
                r['user_id'],
                f'Обновление заказа #{oid}\n' + '\n'.join(msgs)
            )
        except Exception:
            pass

    return web.json_response({'ok': True})


async def products_all(request):
    adm(request)
    with conn() as c:
        rows = c.execute(
            'SELECT * FROM products ORDER BY id DESC'
        ).fetchall()

    return web.json_response([
        dict(
            product_dict(r),
            active=1 if r['active'] is None else int(r['active'])
        )
        for r in rows
    ])


async def product_active(request):
    adm(request)

    try:
        pid = int(request.match_info['pid'])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text='Некорректный ID товара')

    try:
        d = await request.json()
    except Exception:
        raise web.HTTPBadRequest(text='Некорректный JSON')

    with conn() as c:
        result = c.execute(
            'UPDATE products SET active=? WHERE id=?',
            (1 if d.get('active') else 0, pid)
        )
        if result.rowcount == 0:
            raise web.HTTPNotFound(text='Товар не найден')

    return web.json_response({'ok': True})


async def menu(app):
    # Set the admin panel button for ADMIN_IDS only.
    url = os.getenv('WEBAPP_URL', '').strip().rstrip('/')

    if not url.startswith('https://') or os.getenv('ADMIN_MENU_BUTTON', '1') == '0':
        return

    from app_bot import bot
    from aiogram.types import MenuButtonWebApp, WebAppInfo

    for aid in ADMIN_IDS:
        try:
            await bot.set_chat_menu_button(
                chat_id=aid,
                menu_button=MenuButtonWebApp(
                    text='Админ-панель',
                    web_app=WebAppInfo(url=url + '/admin')
                )
            )
        except Exception:
            pass


def register_admin(app):
    app.middlewares.insert(0, static_mw)

    r = app.router
    r.add_get('/api/admin/x/stats', stats)
    r.add_get('/api/admin/x/orders', orders)
    r.add_get('/api/admin/x/receipt/{oid}/{kind}', receipt)
    r.add_post('/api/admin/x/order', order_update)
    r.add_get('/api/admin/x/products', products_all)
    r.add_post('/api/admin/x/product/{pid}/active', product_active)

    app.on_startup.append(lambda a: asyncio.ensure_future(menu(a)))
