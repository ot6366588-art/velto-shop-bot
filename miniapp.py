import os, json, hmac, hashlib, time, sqlite3, asyncio
from urllib.parse import parse_qsl
from aiohttp import web
from aiogram.types import WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile
from html import escape

DB_PATH=os.getenv('DB_PATH','velto_shop.db')
TOKEN=os.getenv('BOT_TOKEN','').strip()
ADMIN_IDS={int(x) for x in os.getenv('ADMIN_IDS','').replace(' ','').split(',') if x}
SHOP_NAME=os.getenv('SHOP_NAME','Velto.Shop')
HUMO_CARD=os.getenv('HUMO_CARD','')
UZCARD_CARD=os.getenv('UZCARD_CARD','')
PAYMENT_HOLDER=os.getenv('PAYMENT_HOLDER','')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(BASE_DIR, 'index.html')

def conn():
    c=sqlite3.connect(DB_PATH); c.row_factory=sqlite3.Row; return c

def migrate():
    with conn() as c:
        cols={r['name'] for r in c.execute('PRAGMA table_info(orders)')}
        additions={'payment_method':'TEXT','cargo_amount':'INTEGER DEFAULT 0','cargo_status':"TEXT DEFAULT 'not_set'",'cargo_receipt_id':'TEXT','customer_lang':"TEXT DEFAULT 'ru'"}
        for k,v in additions.items():
            if k not in cols: c.execute(f'ALTER TABLE orders ADD COLUMN {k} {v}')
        c.execute('CREATE TABLE IF NOT EXISTS support_messages(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,order_id INTEGER,message TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
        c.execute('CREATE TABLE IF NOT EXISTS shop_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        defaults={
            'shop_name':SHOP_NAME,'hero_title_ru':'Твой стиль.\nТвои правила.','hero_title_uz':'Sening uslubing.\nSening qoidalaring.',
            'hero_subtitle_ru':'Одежда и аксессуары с доставкой','hero_subtitle_uz':'Kiyim va aksessuarlar yetkazib berish bilan',
            'hero_badge':'NEW SEASON','accent_color':'#171717','background_color':'#ffffff','text_color':'#171717',
            'air_rate_100g':'15000','auto_rate_100g':'12000','humo_card':HUMO_CARD,'uzcard_card':UZCARD_CARD,
            'payment_holder':PAYMENT_HOLDER,'support_username':'','hero_video_file_id':'','logo_file_id':''
        }
        for k,v in defaults.items(): c.execute('INSERT OR IGNORE INTO shop_settings(key,value) VALUES(?,?)',(k,str(v)))

def verify_init_data(raw):
    if not raw or not TOKEN: raise web.HTTPUnauthorized(text='Open from Telegram')
    data=dict(parse_qsl(raw, keep_blank_values=True)); received=data.pop('hash',None)
    if not received: raise web.HTTPUnauthorized(text='Invalid Telegram data')
    check='\n'.join(f'{k}={v}' for k,v in sorted(data.items()))
    secret=hmac.new(b'WebAppData',TOKEN.encode(),hashlib.sha256).digest()
    expected=hmac.new(secret,check.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,received): raise web.HTTPUnauthorized(text='Telegram authentication failed')
    auth_date=int(data.get('auth_date','0'))
    if time.time()-auth_date>86400: raise web.HTTPUnauthorized(text='Session expired; reopen the shop')
    try: user=json.loads(data['user'])
    except Exception: raise web.HTTPUnauthorized(text='User data missing')
    return user

@web.middleware
async def auth_middleware(request, handler):
    if request.path in ('/','/index.html','/style.css','/app.js','/health') or request.path.startswith('/photo/') or request.path.startswith('/media/'): return await handler(request)
    raw=request.headers.get('X-Telegram-Init-Data','')
    request['tg_user']=verify_init_data(raw)
    return await handler(request)

def product_dict(r):
    return {'id':r['id'],'name_ru':r['name_ru'] or '','name_uz':r['name_uz'] or '', 'price':r['price'] or 0,'sizes':[x.strip() for x in (r['sizes'] or '').split(',') if x.strip()],'stock':r['stock'] or 0,'photo':f"/photo/{r['id']}" if r['photo_id'] else None}

async def index(request): return web.FileResponse(INDEX)
async def health(request): return web.json_response({'ok':True})
async def config(request):
    u=request['tg_user']
    with conn() as c: settings={r['key']:r['value'] for r in c.execute('SELECT key,value FROM shop_settings')}
    return web.json_response({'shop':settings.get('shop_name',SHOP_NAME),'user':{'id':u['id'],'name':u.get('first_name','')},'admin':u['id'] in ADMIN_IDS,'cards':{'humo':settings.get('humo_card',HUMO_CARD),'uzcard':settings.get('uzcard_card',UZCARD_CARD)},'holder':settings.get('payment_holder',PAYMENT_HOLDER),'settings':settings,'hero_video':bool(settings.get('hero_video_file_id')),'logo':bool(settings.get('logo_file_id'))})
async def products(request):
    with conn() as c: rows=c.execute('SELECT * FROM products WHERE active=1 AND stock>0 ORDER BY id DESC').fetchall()
    return web.json_response([product_dict(r) for r in rows])
async def photo(request):
    pid=int(request.match_info['pid'])
    with conn() as c: r=c.execute('SELECT photo_id FROM products WHERE id=?',(pid,)).fetchone()
    if not r or not r['photo_id']: raise web.HTTPNotFound()
    from app_bot import bot
    f=await bot.get_file(r['photo_id']); stream=await bot.download_file(f.file_path)
    return web.Response(body=stream.read(),content_type='image/jpeg',headers={'Cache-Control':'public,max-age=3600'})
async def orders(request):
    uid=request['tg_user']['id']
    with conn() as c: rows=c.execute('SELECT id,total,items,status,created_at,payment_method,cargo_amount,cargo_status FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 30',(uid,)).fetchall()
    return web.json_response([dict(r) for r in rows])
async def create_order(request):
    u=request['tg_user']; data=await request.json(); items=data.get('items') or []
    name=(data.get('name') or '').strip(); phone=(data.get('phone') or '').strip(); address=(data.get('address') or '').strip(); method=data.get('payment_method')
    if not name or not phone or not address or method not in ('HUMO','Uzcard') or not items: raise web.HTTPBadRequest(text='Заполните все поля')
    with conn() as c: pay={r['key']:r['value'] for r in c.execute("SELECT key,value FROM shop_settings WHERE key IN ('humo_card','uzcard_card','payment_holder')")}
    humo_card=pay.get('humo_card',HUMO_CARD); uzcard_card=pay.get('uzcard_card',UZCARD_CARD); payment_holder=pay.get('payment_holder',PAYMENT_HOLDER)
    if method=='HUMO' and not humo_card or method=='Uzcard' and not uzcard_card: raise web.HTTPBadRequest(text='Этот способ оплаты пока не настроен')
    lines=[]; total=0; normalized=[]
    with conn() as c:
        for item in items:
            pid=int(item.get('product_id',0)); qty=max(1,min(20,int(item.get('qty',1)))); size=str(item.get('size',''))
            p=c.execute('SELECT * FROM products WHERE id=? AND active=1',(pid,)).fetchone()
            if not p or p['stock']<qty or size not in [x.strip() for x in (p['sizes'] or '').split(',')]: raise web.HTTPBadRequest(text='Товар или размер уже недоступен')
            total+=p['price']*qty; label=p['name_ru'] or p['name_uz']; lines.append(f"{label} / {size} × {qty} — {p['price']*qty:,} сум")
            normalized.append((pid,qty))
        cur=c.execute("INSERT INTO orders(user_id,customer_name,phone,address,total,items,status,created_at,payment_method) VALUES(?,?,?,?,?,?,?,?,?)",(u['id'],name,phone,address,total,'\n'.join(lines),'Ожидает оплаты товара',time.strftime('%Y-%m-%d %H:%M:%S'),method))
        oid=cur.lastrowid
        for pid,qty in normalized: c.execute('UPDATE products SET stock=stock-? WHERE id=?',(qty,pid))
    from app_bot import bot, ADMIN_IDS as admins
    card=humo_card if method=='HUMO' else uzcard_card
    for aid in admins:
        try: await bot.send_message(aid,f'🛎 Новый заказ #{oid}\nПокупатель: {escape(name)}\nТелефон: {escape(phone)}\nАдрес: {escape(address)}\nСумма товара: {total:,} сум\nОплата: {method}')
        except Exception: pass
    return web.json_response({'id':oid,'total':total,'method':method,'card':card,'holder':payment_holder})
async def receipt(request):
    u=request['tg_user']; data=await request.post(); oid=int(data.get('order_id',0)); f=data.get('receipt')
    if not f or not getattr(f,'file',None): raise web.HTTPBadRequest(text='Прикрепите фото чека')
    content=f.file.read()
    if len(content)>8*1024*1024: raise web.HTTPBadRequest(text='Фото должно быть меньше 8 МБ')
    from app_bot import bot
    msg=await bot.send_photo(next(iter(ADMIN_IDS)) if ADMIN_IDS else u['id'],BufferedInputFile(content,filename='receipt.jpg'),caption=f'Чек по заказу #{oid} от пользователя {u["id"]}')
    with conn() as c:
        row=c.execute('SELECT user_id FROM orders WHERE id=?',(oid,)).fetchone()
        if not row or row['user_id']!=u['id']: raise web.HTTPForbidden()
        c.execute("UPDATE orders SET receipt_id=?,status='Проверка оплаты товара' WHERE id=?",(msg.photo[-1].file_id,oid))
    for aid in ADMIN_IDS:
        if not (msg.chat.id==aid):
            try: await bot.send_photo(aid,msg.photo[-1].file_id,caption=f'Чек по заказу #{oid} от пользователя {u["id"]}')
            except Exception: pass
    return web.json_response({'ok':True})
async def admin_orders(request):
    if request['tg_user']['id'] not in ADMIN_IDS: raise web.HTTPForbidden()
    with conn() as c: rows=c.execute('SELECT id,user_id,customer_name,phone,address,total,status,payment_method,cargo_amount,cargo_status,items,created_at FROM orders ORDER BY id DESC LIMIT 100').fetchall()
    return web.json_response([dict(r) for r in rows])
async def admin_update(request):
    if request['tg_user']['id'] not in ADMIN_IDS: raise web.HTTPForbidden()
    d=await request.json(); oid=int(d.get('order_id',0)); status=str(d.get('status',''))[:80]; cargo=d.get('cargo_amount'); cargo_status=str(d.get('cargo_status',''))[:80]
    with conn() as c:
        if cargo is not None:
            cargo=max(0,int(cargo)); c.execute("UPDATE orders SET cargo_amount=?,cargo_status='Ожидает оплаты карго' WHERE id=?",(cargo,oid))
        if status: c.execute('UPDATE orders SET status=? WHERE id=?',(status,oid))
        if cargo_status: c.execute('UPDATE orders SET cargo_status=? WHERE id=?',(cargo_status,oid))
        r=c.execute('SELECT user_id FROM orders WHERE id=?',(oid,)).fetchone()
    if r:
        from app_bot import bot
        try: await bot.send_message(r['user_id'],f'Обновление заказа #{oid}: {status or "Стоимость карго установлена: "+str(cargo)+" сум"}')
        except Exception: pass
    return web.json_response({'ok':True})
async def cargo_receipt(request):
    u=request['tg_user']; d=await request.post(); oid=int(d.get('order_id',0)); f=d.get('receipt')
    if not f or not getattr(f,'file',None): raise web.HTTPBadRequest(text='Прикрепите чек')
    from app_bot import bot
    content=f.file.read(); msg=await bot.send_photo(next(iter(ADMIN_IDS)) if ADMIN_IDS else u['id'],BufferedInputFile(content,filename='cargo.jpg'),caption=f'Чек КАРГО по заказу #{oid}, пользователь {u["id"]}')
    with conn() as c:
        r=c.execute('SELECT user_id FROM orders WHERE id=?',(oid,)).fetchone()
        if not r or r['user_id']!=u['id']: raise web.HTTPForbidden()
        c.execute("UPDATE orders SET cargo_receipt_id=?,cargo_status='Проверка оплаты карго' WHERE id=?",(msg.photo[-1].file_id,oid))
    for aid in ADMIN_IDS:
        if msg.chat.id!=aid:
            try: await bot.send_photo(aid,msg.photo[-1].file_id,caption=f'Чек КАРГО заказа #{oid}')
            except Exception: pass
    return web.json_response({'ok':True})
async def support(request):
    u=request['tg_user']; d=await request.json(); msg=(d.get('message') or '').strip(); oid=d.get('order_id')
    if not msg: raise web.HTTPBadRequest(text='Напишите сообщение')
    with conn() as c: c.execute('INSERT INTO support_messages(user_id,order_id,message) VALUES(?,?,?)',(u['id'],oid,msg))
    from app_bot import bot
    for aid in ADMIN_IDS:
        try: await bot.send_message(aid,f'💬 Поддержка Velto.Shop\nПользователь: {u["id"]}\nЗаказ: {oid or "—"}\n\n{escape(msg)}')
        except Exception: pass
    return web.json_response({'ok':True})



ADMIN_SETTING_KEYS={
    'shop_name','hero_title_ru','hero_title_uz','hero_subtitle_ru','hero_subtitle_uz','hero_badge',
    'accent_color','background_color','text_color','air_rate_100g','auto_rate_100g',
    'humo_card','uzcard_card','payment_holder','support_username'
}

def require_admin(request):
    if request['tg_user']['id'] not in ADMIN_IDS: raise web.HTTPForbidden(text='Admin only')

async def admin_settings(request):
    require_admin(request)
    with conn() as c: settings={r['key']:r['value'] for r in c.execute('SELECT key,value FROM shop_settings')}
    return web.json_response(settings)

async def admin_settings_save(request):
    require_admin(request)
    data=await request.json()
    clean={}
    for key in ADMIN_SETTING_KEYS:
        if key not in data: continue
        value=str(data[key]).strip()[:500]
        if key in ('air_rate_100g','auto_rate_100g'):
            try: value=str(max(0,min(10000000,int(value))))
            except Exception: raise web.HTTPBadRequest(text='Тариф должен быть числом')
        if key in ('accent_color','background_color','text_color'):
            import re
            if not re.fullmatch(r'#[0-9a-fA-F]{6}',value): raise web.HTTPBadRequest(text='Цвет должен быть в формате #RRGGBB')
        clean[key]=value
    with conn() as c:
        for key,value in clean.items(): c.execute('INSERT INTO shop_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,value))
    return web.json_response({'ok':True,'saved':list(clean)})

async def admin_dashboard(request):
    require_admin(request)
    with conn() as c:
        total_orders=c.execute('SELECT COUNT(*) n FROM orders').fetchone()['n']
        pending=c.execute("SELECT COUNT(*) n FROM orders WHERE status NOT IN ('Оплачено','Отправлен','Отменён','paid','sent','cancelled')").fetchone()['n']
        revenue=c.execute("SELECT COALESCE(SUM(total),0) n FROM orders WHERE LOWER(status) LIKE '%оплач%' OR LOWER(status) LIKE '%оплат%' OR LOWER(status) LIKE '%отправ%' OR LOWER(status) LIKE '%достав%' OR LOWER(status) IN ('paid','sent','delivered')").fetchone()['n']
        products_count=c.execute('SELECT COUNT(*) n FROM products WHERE active=1').fetchone()['n']
        low_stock=c.execute('SELECT COUNT(*) n FROM products WHERE active=1 AND stock<=3').fetchone()['n']
        recent=c.execute('SELECT id,total,status,created_at,customer_name FROM orders ORDER BY id DESC LIMIT 5').fetchall()
    return web.json_response({'orders':total_orders,'pending':pending,'revenue':revenue,'products':products_count,'low_stock':low_stock,'recent':[dict(x) for x in recent]})

async def admin_products(request):
    require_admin(request)
    with conn() as c: rows=c.execute('SELECT * FROM products WHERE active=1 ORDER BY id DESC').fetchall()
    return web.json_response([product_dict(r) for r in rows])

async def admin_media_upload(request):
    require_admin(request)
    kind=request.match_info['kind']
    if kind not in ('hero-video','logo'): raise web.HTTPNotFound()
    data=await request.post(); upload=data.get('file')
    if not upload or not getattr(upload,'file',None): raise web.HTTPBadRequest(text='Выберите файл')
    raw=upload.file.read()
    limit=18*1024*1024 if kind=='hero-video' else 8*1024*1024
    if not raw or len(raw)>limit: raise web.HTTPBadRequest(text='Файл слишком большой или пустой (видео до 18 МБ, логотип до 8 МБ)')
    if kind=='hero-video' and not ((getattr(upload,'content_type','') or '').lower()=='video/mp4' or (getattr(upload,'filename','') or '').lower().endswith('.mp4')): raise web.HTTPBadRequest(text='Видео-фон должен быть в формате MP4')
    from app_bot import bot
    admin_id=next(iter(ADMIN_IDS),None)
    if not admin_id: raise web.HTTPBadRequest(text='ADMIN_IDS не настроен')
    try:
        if kind=='hero-video':
            sent=await bot.send_video(admin_id,BufferedInputFile(raw,filename='velto-hero.mp4'),caption='Видео-фон Velto.Shop')
            file_id=sent.video.file_id
            key='hero_video_file_id'
        else:
            sent=await bot.send_photo(admin_id,BufferedInputFile(raw,filename='velto-logo.jpg'),caption='Логотип Velto.Shop')
            file_id=sent.photo[-1].file_id
            key='logo_file_id'
    except Exception as e: raise web.HTTPBadRequest(text='Telegram не принял файл: '+str(e)[:180])
    with conn() as c: c.execute('INSERT INTO shop_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,file_id))
    return web.json_response({'ok':True,'url':'/media/'+kind})

async def admin_media_delete(request):
    require_admin(request)
    kind=request.match_info['kind']; key={'hero-video':'hero_video_file_id','logo':'logo_file_id'}.get(kind)
    if not key: raise web.HTTPNotFound()
    with conn() as c: c.execute('DELETE FROM shop_settings WHERE key=?',(key,))
    return web.json_response({'ok':True})

async def public_media(request):
    kind=request.match_info['kind']; key={'hero-video':'hero_video_file_id','logo':'logo_file_id'}.get(kind)
    if not key: raise web.HTTPNotFound()
    with conn() as c: row=c.execute('SELECT value FROM shop_settings WHERE key=?',(key,)).fetchone()
    if not row or not row['value']: raise web.HTTPNotFound()
    from app_bot import bot
    try:
        info=await bot.get_file(row['value']); stream=await bot.download_file(info.file_path); content=stream.read()
    except Exception: raise web.HTTPBadGateway(text='Не удалось получить медиафайл')
    mime='video/mp4' if kind=='hero-video' else 'image/jpeg'
    headers={'Cache-Control':'public,max-age=300','Accept-Ranges':'bytes'}
    if kind=='hero-video' and request.headers.get('Range'):
        try:
            spec=request.headers['Range'].replace('bytes=','',1); left,right=spec.split('-',1); start=int(left or 0); end=int(right) if right else len(content)-1
            if start>=len(content) or end<start: raise ValueError()
            end=min(end,len(content)-1); chunk=content[start:end+1]
            headers.update({'Content-Range':f'bytes {start}-{end}/{len(content)}','Content-Length':str(len(chunk))})
            return web.Response(status=206,body=chunk,content_type=mime,headers=headers)
        except Exception: raise web.HTTPRequestRangeNotSatisfiable()
    headers['Content-Length']=str(len(content))
    return web.Response(body=content,content_type=mime,headers=headers)

async def admin_product_save(request):
    u=request['tg_user']
    if u['id'] not in ADMIN_IDS: raise web.HTTPForbidden()
    data=await request.post(); pid=int(data.get('id') or 0)
    name_ru=(data.get('name_ru') or '').strip(); name_uz=(data.get('name_uz') or '').strip()
    sizes=(data.get('sizes') or '').strip(); price=int(data.get('price') or 0); stock=int(data.get('stock') or 0)
    if not name_ru or not name_uz or price<1 or stock<0 or not sizes: raise web.HTTPBadRequest(text='Заполните название, цену, размеры и остаток')
    photo_id=None; upload=data.get('photo')
    if upload and getattr(upload,'file',None):
        if not ADMIN_IDS: raise web.HTTPBadRequest(text='ADMIN_IDS не настроен')
        raw=upload.file.read()
        if len(raw)>8*1024*1024: raise web.HTTPBadRequest(text='Фото должно быть меньше 8 МБ')
        from app_bot import bot
        sent=await bot.send_photo(next(iter(ADMIN_IDS)),BufferedInputFile(raw,filename='product.jpg'),caption='Фото товара для каталога Velto.Shop')
        photo_id=sent.photo[-1].file_id
    with conn() as c:
        if pid:
            if photo_id: c.execute('UPDATE products SET name_ru=?,name_uz=?,price=?,sizes=?,stock=?,photo_id=?,active=1 WHERE id=?',(name_ru,name_uz,price,sizes,stock,photo_id,pid))
            else: c.execute('UPDATE products SET name_ru=?,name_uz=?,price=?,sizes=?,stock=?,active=1 WHERE id=?',(name_ru,name_uz,price,sizes,stock,pid))
        else:
            c.execute('INSERT INTO products(name_ru,name_uz,price,sizes,stock,photo_id,active) VALUES(?,?,?,?,?,?,1)',(name_ru,name_uz,price,sizes,stock,photo_id))
            pid=c.execute('SELECT last_insert_rowid()').fetchone()[0]
    return web.json_response({'ok':True,'id':pid})

async def admin_product_delete(request):
    if request['tg_user']['id'] not in ADMIN_IDS: raise web.HTTPForbidden()
    pid=int(request.match_info['pid'])
    with conn() as c: c.execute('UPDATE products SET active=0 WHERE id=?',(pid,))
    return web.json_response({'ok':True})



def create_app():
    migrate()
    app = web.Application(
        middlewares=[auth_middleware],
        client_max_size=50 * 1024 * 1024
    )

    app.router.add_get('/', index)
    app.router.add_get('/index.html', index)
    app.router.add_get('/style.css', lambda r: web.FileResponse(os.path.join(BASE_DIR, 'style.css')))
    app.router.add_get('/app.js', lambda r: web.FileResponse(os.path.join(BASE_DIR, 'app.js')))

    app.router.add_get('/api/config', config)
    app.router.add_get('/api/products', products)
    app.router.add_get('/photo/{pid}', photo)
    app.router.add_get('/media/{kind}', public_media)

    app.router.add_get('/api/orders', orders)
    app.router.add_post('/api/orders', create_order)
    app.router.add_post('/api/receipt', receipt)
    app.router.add_post('/api/cargo-receipt', cargo_receipt)

    app.router.add_get('/api/admin/dashboard', admin_dashboard)
    app.router.add_get('/api/admin/products', admin_products)
    app.router.add_get('/api/admin/settings', admin_settings)
    app.router.add_post('/api/admin/settings', admin_settings_save)
    app.router.add_post('/api/admin/media/{kind}', admin_media_upload)
    app.router.add_delete('/api/admin/media/{kind}', admin_media_delete)

    app.router.add_get('/api/admin/orders', admin_orders)
    app.router.add_post('/api/admin/order', admin_update)
    app.router.add_post('/api/admin/product', admin_product_save)
    app.router.add_delete('/api/admin/product/{pid}', admin_product_delete)
    app.router.add_post('/api/support', support)

    from admin_extra import register_admin
    register_admin(app)
    
    return app


async def start_web_server():
    runner=web.AppRunner(create_app())
    await runner.setup()
    site=web.TCPSite(runner,'0.0.0.0',int(os.getenv('PORT','8080')))
    await site.start()
    return runner
