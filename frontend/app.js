const tg=window.Telegram?.WebApp;tg?.ready();tg?.expand();
const $=s=>document.querySelector(s), money=n=>new Intl.NumberFormat('ru-RU').format(n)+' сум';
let products=[],cart=JSON.parse(sessionStorage.getItem('velto_cart')||'{}');
function headers(){return {'Content-Type':'application/json','X-Telegram-Init-Data':tg?.initData||''}}
async function api(url,opts={}){const r=await fetch(url,{...opts,headers:{...headers(),...(opts.headers||{})}});let d=await r.json().catch(()=>({detail:'Ошибка сервера'}));if(!r.ok)throw Error(d.detail||'Ошибка');return d}
async function load(){try{products=await api('/api/products');render();let cats=await api('/api/categories');$('#category').innerHTML='<option value="">Все категории</option>'+cats.map(c=>`<option>${esc(c)}</option>`).join('')}catch(e){$('#products').innerHTML=`<p class="empty">${esc(e.message)}<br>Откройте магазин через Telegram.</p>`}}
function esc(s=''){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function render(){let q=$('#search').value.toLowerCase(),cat=$('#category').value;let list=products.filter(p=>(!cat||p.category===cat)&&p.title.toLowerCase().includes(q));$('#count').textContent=list.length+' товаров';$('#products').innerHTML=list.map(p=>`<article class="product"><img src="${esc(p.image_url||'https://placehold.co/600x750/222/aaa?text=VELTO')}" onerror="this.src='https://placehold.co/600x750/222/aaa?text=VELTO'"><div class="pbody"><h3>${esc(p.title)}</h3><p>${esc(p.description)}</p><div class="price">${money(p.price)}</div><button class="primary" onclick="add(${p.id})">В корзину</button></div></article>`).join('')||'<p class="empty">Товары пока не добавлены</p>';updateCart()}
function add(id){cart[id]=(cart[id]||0)+1;sessionStorage.setItem('velto_cart',JSON.stringify(cart));updateCart();tg?.HapticFeedback?.impactOccurred('light')}
function updateCart(){$('#cartCount').textContent=Object.values(cart).reduce((a,b)=>a+b,0)}
function openModal(html){$('#modalBody').innerHTML=html;$('#modal').classList.remove('hidden')}
$('#close').onclick=()=>$('#modal').classList.add('hidden');
$('#search').oninput=render;$('#category').onchange=render;
$('#calcBtn').onclick=async()=>{let w=Number($('#weight').value);if(!w)return alert('Укажите вес');try{let r=await api(`/api/cargo/quote?weight_grams=${w}&method=${$('#method').value}`);$('#quote').textContent=money(r.cost)}catch(e){alert(e.message)}};
document.querySelectorAll('.bottom button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.bottom button').forEach(x=>x.classList.remove('active'));b.classList.add('active');if(b.dataset.tab==='cart')showCart();if(b.dataset.tab==='cargo')document.querySelector('.cargo').scrollIntoView({behavior:'smooth'});if(b.dataset.tab==='shop')window.scrollTo({top:0,behavior:'smooth'})});
function showCart(){let lines=products.filter(p=>cart[p.id]).map(p=>({p,n:cart[p.id]})),sum=lines.reduce((a,x)=>a+x.p.price*x.n,0);openModal(`<h2>Корзина</h2>${lines.length?lines.map(x=>`<div class="cartline"><span>${esc(x.p.title)} × ${x.n}</span><b>${money(x.p.price*x.n)}</b></div>`).join(''):'<p class="empty">Корзина пуста</p>'}<h3>Итого: ${money(sum)}</h3>${lines.length?`<div class="field"><label>Ваше имя</label><input id="name" placeholder="Имя и фамилия"></div><div class="field"><label>Телефон</label><input id="phone" placeholder="+998..."></div><div class="field"><label>Адрес / комментарий</label><textarea id="address"></textarea></div><button class="primary" id="checkout">Оформить заказ</button>`:''}`);$('#checkout')?.addEventListener('click',checkout)}
function showCart(){
  let lines=products.filter(p=>cart[p.id]).map(p=>({p,n:cart[p.id]}));
  let sum=lines.reduce((a,x)=>a+x.p.price*x.n,0);

  openModal(`
    <h2>Корзина</h2>

    ${lines.length?lines.map(x=>`
      <div class="cartline">
        <span>${esc(x.p.title)} × ${x.n}</span>
        <b>${money(x.p.price*x.n)}</b>
      </div>
    `).join(''):'<p class="empty">Корзина пуста</p>'}

    <h3>Итого: ${money(sum)}</h3>

    ${lines.length?`
      <div class="field">
        <label>Ваше имя</label>
        <input id="name" placeholder="Имя и фамилия">
      </div>

      <div class="field">
        <label>Телефон</label>
        <input id="phone" placeholder="+998...">
      </div>

      <div class="field">
        <label>Адрес доставки</label>
        <textarea id="address"></textarea>
      </div>

      <div class="field">
        <label>Способ доставки</label>
        <select id="delivery_method">
          <option value="air">Авиа</option>
          <option value="auto">Авто</option>
        </select>
        <small>Стоимость карго будет рассчитана после взвешивания посылки.</small>
      </div>

      <div class="field">
        <label>Промокод</label>
        <input id="promo_code" placeholder="Введите промокод">
        <button type="button" id="apply_promo">Применить</button>
        <p id="promo_result"></p>
      </div>

      <div class="field">
        <label>Комментарий к заказу</label>
        <textarea id="comment" placeholder="Дополнительная информация"></textarea>
      </div>

      <button class="primary" id="checkout">
        Оформить заказ
      </button>
    `:''}
  `);

  $('#apply_promo')?.addEventListener('click',async()=>{
    const input=$('#promo_code');
    const code=input.value.trim();

    if(!code)return alert('Введите промокод');

    try{
      const p=await api('/api/promo/validate',{
        method:'POST',
        body:JSON.stringify({code})
      });

      input.dataset.valid='true';

      const discount=p.discount_type==='percent'
        ? Math.floor(sum*p.discount_value/100)
        : Math.min(sum,p.discount_value);

      $('#promo_result').textContent=
        'Промокод применён. Скидка: '+money(discount);

    }catch(e){
      input.dataset.valid='false';
      $('#promo_result').textContent=e.message;
    }
  });

  $('#promo_code')?.addEventListener('input',()=>{
    $('#promo_code').dataset.valid='false';
    $('#promo_result').textContent='';
  });

  $('#checkout')?.addEventListener('click',checkout);
}


async function checkout(){
  const button=$('#checkout');
  button.disabled=true;

  try{
    const items=Object.entries(cart).map(([id,quantity])=>({
      product_id:Number(id),
      quantity
    }));

    const promoInput=$('#promo_code');

    const r=await api('/api/orders',{
      method:'POST',
      body:JSON.stringify({
        customer_name:$('#name').value,
        phone:$('#phone').value,
        address:$('#address').value,
        delivery_method:$('#delivery_method').value,
        promo_code:promoInput.dataset.valid==='true'
          ? promoInput.value.trim()
          : '',
        comment:$('#comment').value,
        items
      })
    });

    cart={};
    sessionStorage.removeItem('velto_cart');
    updateCart();

    const payment=await api('/api/payment-details').catch(()=>({}));

    openModal(`
      <h2>Заказ №${r.id} создан!</h2>

      <p>Товары: ${money(r.subtotal)}</p>
      <p>Скидка: ${money(r.discount)}</p>
      <h3>К оплате: ${money(r.total)}</h3>

      <p>Доставка: ${r.delivery_method==='air'?'Авиа':'Авто'}</p>
      <p class="muted">Стоимость карго будет рассчитана после взвешивания.</p>

      <hr>

      <h3>Реквизиты для оплаты</h3>
      <p>Банк: ${esc(payment.bank||'Не указан')}</p>
      <p>Карта: ${esc(payment.card||'Не указана')}</p>
      <p>Получатель: ${esc(payment.holder||'Не указан')}</p>

      <hr>

      <h3>Отправить чек оплаты</h3>
      <input
        type="file"
        id="receipt_file"
        accept="image/jpeg,image/png,image/webp"
      >

      <button class="primary" id="upload_receipt">
        Отправить чек
      </button>

      <p id="receipt_status"></p>
    `);

    $('#upload_receipt').onclick=()=>uploadPaymentProof(r.id);

    load();

  }catch(e){
    alert(e.message);
    button.disabled=false;
  }
}


async function uploadPaymentProof(orderId){
  const file=$('#receipt_file').files[0];

  if(!file)return alert('Сначала выберите фотографию чека');

  const status=$('#receipt_status');
  status.textContent='Загружаем чек...';

  try{
    const fd=new FormData();
    fd.append('file',file);

    const response=await fetch(
      '/api/orders/'+orderId+'/payment-proof',
      {
        method:'POST',
        headers:{
          'X-Telegram-Init-Data':tg?.initData||''
        },
        body:fd
      }
    );

    const data=await response.json();

    if(!response.ok){
      throw Error(data.detail||'Ошибка загрузки чека');
    }

    status.textContent='Чек отправлен. Ожидайте проверки администратора.';

    $('#upload_receipt').disabled=true;

  }catch(e){
    status.textContent=e.message;
  }
}
$('#ordersBtn').onclick=async()=>{try{let a=await api('/api/my/orders');openModal('<h2>Мои заказы</h2>'+(a.length?a.map(o=>`<div class="cartline"><span>Заказ #${o.id}<br><small>${esc(o.status)} · ${esc(o.payment_status)}</small></span><b>${money(o.total)}</b></div>`).join(''):'<p class="empty">Заказов пока нет</p>'))}catch(e){alert(e.message)}};
load();
