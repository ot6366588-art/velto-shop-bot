const tg=window.Telegram?.WebApp;tg?.ready();tg?.expand();
const $=s=>document.querySelector(s);let cfg={},products=[],cart=JSON.parse(localStorage.getItem('velto_cart')||'[]'),lang='ru',selectedProduct=null,selectedSize='',selectedMethod='HUMO',lastOrder=null;
const tr=(ru,uz)=>lang==='ru'?ru:uz;const money=n=>Number(n||0).toLocaleString('ru-RU')+' сум';const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(path,opts={}){let r=await fetch(path,{...opts,headers:{'X-Telegram-Init-Data':tg?.initData||'',...(opts.body instanceof FormData?{}:{'Content-Type':'application/json'}),...(opts.headers||{})}});if(!r.ok)throw new Error(await r.text());return r.json()}
function toast(s){$('#toast').textContent=s;$('#toast').style.display='block';setTimeout(()=>$('#toast').style.display='none',2600)}
function persist(){localStorage.setItem('velto_cart',JSON.stringify(cart));$('#count').textContent=cart.reduce((a,x)=>a+x.qty,0)}
function showTab(tab){document.querySelectorAll('main section').forEach(x=>x.classList.toggle('hidden',x.id!==tab));document.querySelectorAll('nav button').forEach(x=>x.classList.toggle('active',x.dataset.tab===tab));if(tab==='cart')renderCart();if(tab==='orders')loadOrders()}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>showTab(b.dataset.tab));
async function init(){try{cfg=await api('/api/config');products=await api('/api/products');renderProducts();persist();$('#ru').classList.add('selected');if(cfg.admin){let b=document.createElement('button');b.textContent='⚙ Админ';b.className='primary';b.style.marginTop='20px';b.onclick=loadAdmin;$('#account').appendChild(b)}}catch(e){toast('Откройте магазин через Telegram: '+e.message)}}
function renderProducts(){let q=$('#search').value.toLowerCase();$('#products').innerHTML=products.filter(p=>(p.name_ru+' '+p.name_uz).toLowerCase().includes(q)).map(p=>`<article class="product"><img src="${p.photo||''}" onerror="this.style.visibility='hidden'"><div class="pinfo"><div class="pname">${esc(lang==='ru'?p.name_ru:p.name_uz||p.name_ru)}</div><div class="price">${money(p.price)}</div><button data-id="${p.id}">${tr('Выбрать','Tanlash')}</button></div></article>`).join('')||`<p class="muted">${tr('Товаров пока нет','Hozircha mahsulot yo‘q')}</p>`;document.querySelectorAll('.product button').forEach(b=>b.onclick=()=>openProduct(+b.dataset.id))}
$('#search').oninput=renderProducts;

function openProduct(id) {
  selectedProduct = products.find(p => p.id === id);
  if (!selectedProduct) return;

  const p = selectedProduct;
  const sizes = Array.isArray(p.sizes) ? p.sizes : [];
  selectedSize = sizes[0] || '';

  const stock = Number(p.stock || 0);
  const available = stock > 0;

  $('#modalContent').innerHTML = `
    <div class="product-detail">

      <div class="detail-photo">
        <img src="${esc(p.photo || '')}"
             alt="${esc(p.name_ru)}"
             onerror="this.style.display='none'">
      </div>

      <div class="detail-info">
        <div class="detail-label">VELTO COLLECTION</div>

        <h2>${esc(lang === 'ru' ? p.name_ru : p.name_uz || p.name_ru)}</h2>

        <div class="detail-price">${money(p.price)}</div>

        <div class="detail-divider"></div>

        <p class="detail-heading">
          ${tr('Выберите размер', 'O‘lchamni tanlang')}
        </p>

        <div class="choice detail-sizes">
          ${sizes.map(s => `
            <button data-size="${esc(s)}"
              class="${s === selectedSize ? 'chosen' : ''}">
              ${esc(s)}
            </button>
          `).join('')}
        </div>

        <div class="detail-stock">
          ${available
            ? tr('В наличии: ', 'Mavjud: ') + stock
            : tr('Нет в наличии', 'Mavjud emas')}
        </div>

        <button class="primary detail-add"
                id="addProduct"
                ${!available || !sizes.length ? 'disabled' : ''}>
          ${available
            ? tr('Добавить в корзину', 'Savatchaga qo‘shish')
            : tr('Нет в наличии', 'Mavjud emas')}
        </button>
      </div>
    </div>
  `;

  $('#modal').classList.remove('hidden');

  document.querySelectorAll('[data-size]').forEach(b => {
    b.onclick = () => {
      selectedSize = b.dataset.size;
      document.querySelectorAll('[data-size]').forEach(x => {
        x.classList.toggle('chosen', x === b);
      });
    };
  });

  $('#addProduct').onclick = () => {
    if (!available || !selectedSize) return;

    const existing = cart.find(
      x => x.product_id === id && x.size === selectedSize
    );

    if ((existing?.qty || 0) >= stock) {
      return toast(tr('Недостаточно товара на складе', 'Omborda mahsulot yetarli emas'));
    }

    if (existing) existing.qty++;
    else cart.push({
      product_id: id,
      size: selectedSize,
      qty: 1
    });

    persist();
    $('#modal').classList.add('hidden');
    toast(tr('Добавлено в корзину', 'Savatchaga qo‘shildi'));
  };
}

$('#closeModal').onclick=()=>$('#modal').classList.add('hidden');$('#modal').onclick=e=>{if(e.target.id==='modal')$('#modal').classList.add('hidden')};

function renderCart() {
  let total = 0;

  const validCart = cart.filter(x =>
    products.some(p => p.id === x.product_id)
  );

  if (validCart.length !== cart.length) {
    cart = validCart;
    persist();
  }

  $('#cartItems').innerHTML = cart.map((x, i) => {
    const p = products.find(p => p.id === x.product_id);
    if (!p) return '';

    total += p.price * x.qty;

    return `
      <article class="cart-product">
        <img class="cart-photo"
             src="${esc(p.photo || '')}"
             alt="${esc(p.name_ru)}"
             onerror="this.style.visibility='hidden'">

        <div class="cart-product-info">
          <div class="cart-product-name">
            ${esc(lang === 'ru' ? p.name_ru : p.name_uz || p.name_ru)}
          </div>

          <div class="cart-product-size">
            ${tr('Размер', 'O‘lcham')}: ${esc(x.size)}
          </div>

          <div class="cart-product-price">
            ${money(p.price)}
          </div>

          <div class="cart-controls">
            <button data-minus="${i}">−</button>
            <span>${x.qty}</span>
            <button data-plus="${i}">+</button>
            <button class="cart-remove" data-remove="${i}">
              ${tr('Удалить', 'O‘chirish')}
            </button>
          </div>
        </div>
      </article>
    `;
  }).join('') || `
    <div class="empty-cart">
      <div class="empty-cart-icon">
        <svg viewBox="0 0 24 24">
          <path d="M3 3h2l2.2 12.2a2 2 0 0 0 2 1.7h8.7a2 2 0 0 0 1.9-1.5L22 7H6"/>
          <circle cx="10" cy="20" r="1"/>
          <circle cx="18" cy="20" r="1"/>
        </svg>
      </div>
      <h3>${tr('Ваша корзина пуста', 'Savatchangiz bo‘sh')}</h3>
      <p>${tr('Добавьте товары, которые вам понравились.', 'Yoqtirgan mahsulotlaringizni qo‘shing.')}</p>
    </div>
  `;

  $('#cartTotal').innerHTML = `
    <div class="cart-summary">
      <span>${tr('Товары', 'Mahsulotlar')}</span>
      <strong>${money(total)}</strong>
    </div>
    <div class="cart-summary cart-final">
      <span>${tr('Итого', 'Jami')}</span>
      <strong>${money(total)}</strong>
    </div>
    <p class="cart-note">
      ${tr('Стоимость карго рассчитывается отдельно.', 'Kargo narxi alohida hisoblanadi.')}
    </p>
  `;

  document.querySelectorAll('[data-minus]').forEach(b =>
    b.onclick = () => change(+b.dataset.minus, -1)
  );

  document.querySelectorAll('[data-plus]').forEach(b =>
    b.onclick = () => {
      const item = cart[+b.dataset.plus];
      const p = products.find(p => p.id === item.product_id);

      if (item.qty >= Number(p?.stock || 0)) {
        return toast(tr('Больше нет в наличии', 'Omborda yetarli emas'));
      }

      change(+b.dataset.plus, 1);
    }
  );

  document.querySelectorAll('[data-remove]').forEach(b =>
    b.onclick = () => {
      cart.splice(+b.dataset.remove, 1);
      persist();
      renderCart();
    }
  );

  $('#checkoutBtn').disabled = !cart.length;
}

function change(i,d){cart[i].qty+=d;if(cart[i].qty<1)cart.splice(i,1);persist();renderCart()}
$('#checkoutBtn').onclick=()=>{if(!cart.length)return;$('#modalContent').innerHTML=`<h2>${tr('Оформление заказа','Buyurtma berish')}</h2><label>${tr('Ваше имя','Ismingiz')}</label><input id="cname" value="${esc(cfg.user?.name||'')}"><label>${tr('Телефон','Telefon')}</label><input id="cphone" placeholder="+998..."><label>${tr('Адрес доставки','Yetkazib berish manzili')}</label><textarea id="caddress"></textarea><label>${tr('Оплата товара','Tovar to‘lovi')}</label><div class="choice"><button class="chosen" data-method="HUMO">HUMO</button><button data-method="Uzcard">Uzcard</button></div><p class="muted">${tr('Карго оплачивается отдельно после расчёта стоимости администратором.','Kargo narxi administrator hisoblaganidan keyin alohida to‘lanadi.')}</p><button class="primary" id="placeOrder">${tr('Создать заказ','Buyurtma yaratish')}</button>`;$('#modal').classList.remove('hidden');document.querySelectorAll('[data-method]').forEach(b=>b.onclick=()=>{selectedMethod=b.dataset.method;document.querySelectorAll('[data-method]').forEach(x=>x.classList.toggle('chosen',x===b))});$('#placeOrder').onclick=placeOrder};
async function placeOrder(){try{let data=await api('/api/orders',{method:'POST',body:JSON.stringify({name:$('#cname').value,phone:$('#cphone').value,address:$('#caddress').value,payment_method:selectedMethod,items:cart})});lastOrder=data;cart=[];persist();paymentSheet(data)}catch(e){toast(e.message)}}
function paymentSheet(o){$('#modalContent').innerHTML=`<h2>Заказ #${o.id}</h2><p>${tr('К оплате за товар: ','Tovar uchun to‘lov: ')}<b>${money(o.total)}</b></p><p>${tr('Переведите на карту','Kartaga pul o‘tkazing')}: <b>${o.method}</b></p><div class="order"><b>${esc(o.card)}</b><p>${tr('Получатель: ','Qabul qiluvchi: ')}${esc(o.holder)}</p><button id="copyCard">${tr('Копировать номер карты','Karta raqamini nusxalash')}</button></div><label>${tr('Фото/скриншот чека','Chek rasmi')}</label><input id="receiptFile" type="file" accept="image/*"><button class="primary" id="sendReceipt">${tr('Отправить чек','Chekni yuborish')}</button><p class="muted">${tr('После проверки администратором статус заказа обновится. Карго будет оплачено отдельно.','Administrator tekshirganidan keyin buyurtma holati yangilanadi. Kargo alohida to‘lanadi.')}</p>`;$('#copyCard').onclick=()=>navigator.clipboard?.writeText(o.card);$('#sendReceipt').onclick=()=>uploadReceipt('/api/receipt',o.id,'receiptFile')}
async function uploadReceipt(url,id,input){let f=$('#'+input).files[0];if(!f)return toast(tr('Выберите фото чека','Chek rasmini tanlang'));let d=new FormData();d.append('order_id',id);d.append('receipt',f);try{await api(url,{method:'POST',body:d});toast(tr('Чек отправлен на проверку','Chek tekshiruvga yuborildi'));$('#modal').classList.add('hidden');showTab('orders')}catch(e){toast(e.message)}}
async function loadOrders(){try{let rows=await api('/api/orders');$('#ordersList').innerHTML=rows.map(o=>`<div class="order"><b>Заказ #${o.id}</b><p>${money(o.total)} · ${esc(o.status)}</p><p class="muted">Оплата товара: ${esc(o.payment_method||'—')}</p>${o.cargo_amount>0?`<p>Карго: ${money(o.cargo_amount)} · ${esc(o.cargo_status)}</p>${!String(o.cargo_status).includes('оплачено')?`<button class="primary" data-cargo="${o.id}">Оплатить карго / Отправить чек</button>`:''}`:''}<p class="muted">${esc(o.items||'')}</p></div>`).join('')||`<p class="muted">${tr('Заказов пока нет','Hozircha buyurtmalar yo‘q')}</p>`;document.querySelectorAll('[data-cargo]').forEach(b=>b.onclick=()=>cargoPayment(+b.dataset.cargo,rows.find(x=>x.id===+b.dataset.cargo)))}catch(e){toast(e.message)}}
function cargoPayment(id,o){let method='HUMO';const card=()=>cfg.cards[method==='HUMO'?'humo':'uzcard'];$('#modalContent').innerHTML=`<h2>Карго · Заказ #${id}</h2><p>${tr('К оплате за карго: ','Kargo to‘lovi: ')}<b>${money(o.cargo_amount)}</b></p><div class="choice"><button class="chosen" data-cm="HUMO">HUMO</button><button data-cm="Uzcard">Uzcard</button></div><div class="order"><b id="cargoCard">${esc(card())}</b><p>${tr('Получатель: ','Qabul qiluvchi: ')}${esc(cfg.holder)}</p></div><label>Фото чека</label><input id="cargoFile" type="file" accept="image/*"><button class="primary" id="sendCargo">Отправить чек карго</button>`;$('#modal').classList.remove('hidden');document.querySelectorAll('[data-cm]').forEach(b=>b.onclick=()=>{method=b.dataset.cm;document.querySelectorAll('[data-cm]').forEach(x=>x.classList.toggle('chosen',x===b));$('#cargoCard').textContent=card()});$('#sendCargo').onclick=()=>uploadReceipt('/api/cargo-receipt',id,'cargoFile')}
$('#supportBtn').onclick=async()=>{try{await api('/api/support',{method:'POST',body:JSON.stringify({message:$('#supportText').value})});$('#supportText').value='';toast(tr('Сообщение отправлено','Xabar yuborildi'))}catch(e){toast(e.message)}};
async function loadAdmin(){try{let [rows,ps]=await Promise.all([api('/api/admin/orders'),api('/api/products')]);$('#modalContent').innerHTML=`<h2>Админ-панель</h2><button class="primary" id="newProduct">＋ Добавить товар</button><h3>Товары</h3>`+ps.map(p=>`<div class="order"><b>${esc(p.name_ru)}</b><p>${money(p.price)} · Остаток: ${p.stock} · ID ${p.id}</p><button data-edit="${p.id}">Изменить</button> <button data-del="${p.id}">Удалить</button></div>`).join('')+'<h3>Заказы</h3>'+rows.map(o=>`<div class="order"><b>#${o.id} · ${esc(o.customer_name)}</b><p>${money(o.total)} · ${esc(o.payment_method||'')}</p><p class="muted">${esc(o.phone)} · ${esc(o.address)}</p><p>${esc(o.items||'')}</p><label>Статус</label><input id="st${o.id}" value="${esc(o.status)}"><label>Стоимость карго (сум)</label><input id="cg${o.id}" type="number" min="0" value="${o.cargo_amount||''}"><button class="primary" data-save="${o.id}">Сохранить заказ</button></div>`).join('');$('#modal').classList.remove('hidden');$('#newProduct').onclick=()=>productForm();document.querySelectorAll('[data-edit]').forEach(b=>b.onclick=()=>productForm(ps.find(p=>p.id===+b.dataset.edit)));document.querySelectorAll('[data-del]').forEach(b=>b.onclick=async()=>{if(!confirm('Удалить товар из каталога?'))return;try{await api('/api/admin/product/'+b.dataset.del,{method:'DELETE'});toast('Товар удалён');loadAdmin()}catch(e){toast(e.message)}});document.querySelectorAll('[data-save]').forEach(b=>b.onclick=async()=>{let id=+b.dataset.save;try{await api('/api/admin/order',{method:'POST',body:JSON.stringify({order_id:id,status:$('#st'+id).value,cargo_amount:$('#cg'+id).value===''?null:+$('#cg'+id).value})});toast('Заказ обновлён');}catch(e){toast(e.message)}})}catch(e){toast(e.message)}}
function productForm(p={}){$('#modalContent').innerHTML=`<h2>${p.id?'Изменить товар':'Новый товар'}</h2><label>Название RU</label><input id="pnru" value="${esc(p.name_ru||'')}"><label>Название UZ</label><input id="pnuz" value="${esc(p.name_uz||'')}"><label>Цена (сум)</label><input id="pprice" type="number" value="${p.price||''}"><label>Размеры через запятую (S,M,L)</label><input id="psizes" value="${esc((p.sizes||[]).join(','))}"><label>Остаток</label><input id="pstock" type="number" value="${p.stock??''}"><label>Фото товара ${p.photo?'(выберите новое, чтобы заменить)':''}</label><input id="pphoto" type="file" accept="image/*"><button class="primary" id="saveProduct">Сохранить товар</button><button class="primary" id="backAdmin" style="margin-top:8px;background:#444;color:white">Назад</button>`;$('#backAdmin').onclick=loadAdmin;$('#saveProduct').onclick=async()=>{let d=new FormData();if(p.id)d.append('id',p.id);d.append('name_ru',$('#pnru').value);d.append('name_uz',$('#pnuz').value);d.append('price',$('#pprice').value);d.append('sizes',$('#psizes').value);d.append('stock',$('#pstock').value);if($('#pphoto').files[0])d.append('photo',$('#pphoto').files[0]);try{await api('/api/admin/product',{method:'POST',body:d});products=await api('/api/products');renderProducts();toast('Товар сохранён');loadAdmin()}catch(e){toast(e.message)}}}
$('#ru').onclick=()=>{lang='ru';$('#ru').classList.add('selected');$('#uz').classList.remove('selected');renderProducts();renderCart()};$('#uz').onclick=()=>{lang='uz';$('#uz').classList.add('selected');$('#ru').classList.remove('selected');renderProducts();renderCart()};init();
