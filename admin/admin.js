
const tg = window.Telegram?.WebApp;
tg?.ready();
tg?.expand();

const $ = selector => document.querySelector(selector);

const H = {
  'Content-Type': 'application/json',
  'X-Telegram-Init-Data': tg?.initData || ''
};

const fmt = n =>
  new Intl.NumberFormat('ru-RU').format(n || 0) + ' сум';

async function api(url, options = {}) {
  const response = await fetch('/api' + url, {
    ...options,
    headers: {
      ...H,
      ...options.headers
    }
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.detail || 'Ошибка API: ' + response.status);
  }

  return data;
}


function page(p){
  document.querySelectorAll('aside button').forEach(b=>{
    b.style.color=b.dataset.page===p?'#d7ff64':'#ccc';
  });

    $('#heading').textContent={
    overview:'Обзор',
    products:'Товары',
    orders:'Заказы',
    analytics:'Аналитика',
    design:'Дизайн магазина',
    payment:'Оплата и промокоды'
  }[p];

  const pages={
    overview,
    products,
    orders,
    analytics,
    design,
    payment
  };

  if(pages[p]){
    pages[p]().catch(e=>{
      $('#content').textContent='Ошибка: '+e.message;
    });
  }
}


async function overview(){let d=await api('/admin/overview');$('#content').innerHTML=`<div class="stats">${[['Товары',d.products],['Все заказы',d.orders],['Новые заказы',d.new_orders],['Клиенты',d.customers],['Оплаченная выручка',fmt(d.paid_revenue)]].map(x=>`<div class="stat"><span>${x[0]}</span><strong>${x[1]}</strong></div>`).join('')}</div><div class="panel">Показатели обновляются по данным заказов и каталога.</div>`}


async function products(){
  let a = await api('/admin/products');

  $('#content').innerHTML = `
    <div class="panel">
      <h3>Добавить товар</h3>

      <form id="add">
        <input name="title" placeholder="Название" required>
        <input name="price" type="number" placeholder="Цена" required>
        <input name="category" placeholder="Категория" value="Одежда">

        <label>Основные фотографии товара</label>
        <input
          type="file"
          id="product_image"
          accept="image/jpeg,image/png,image/webp"
          multiple
          required
        >

        <p id="product_upload_status">Фото ещё не выбрано</p>

        <textarea name="description" placeholder="Описание товара"></textarea>

        <label>Доступные размеры</label>
        <input
          name="sizes"
          placeholder="Например: S, M, L, XL, XXL"
          value="Стандарт"
        >

        <label>Доступные цвета</label>
        <input
          name="colors"
          id="product_colors"
          placeholder="Например: Чёрный, Белый, Красный"
        >

        <div id="color_uploads"></div>

        <label>Количество на складе</label>
        <input
          name="stock"
          type="number"
          min="0"
          placeholder="Остаток"
          value="0"
        >

        <button class="action" type="submit">Создать товар</button>
      </form>
    </div>

    <div class="panel">
      <table>
        <tr>
          <th>ID</th>
          <th>Товар</th>
          <th>Цена</th>
          <th>Остаток</th>
          <th>Активен</th>
          <th></th>
        </tr>

        ${a.map(p=>`
          <tr>
            <td>${p.id}</td>
            <td>${p.title}</td>
            <td>${fmt(p.price)}</td>
            <td>${p.stock}</td>
            <td>${p.active?'Да':'Нет'}</td>
            <td>
              <button onclick="deleteProduct(${p.id})">удалить</button>
            </td>
          </tr>
        `).join('')}
      </table>
    </div>
  `;

  const colorsInput = $('#product_colors');
  const colorUploads = $('#color_uploads');

  function renderColorUploads(){
    const colors = [...new Set(
      colorsInput.value
        .split(',')
        .map(c => c.trim())
        .filter(Boolean)
    )];

    colorUploads.innerHTML = '';

    colors.forEach(color => {
      const block = document.createElement('div');
      block.className = 'panel';

      const label = document.createElement('label');
      label.textContent = 'Фотографии цвета: ' + color;

      const input = document.createElement('input');
      input.type = 'file';
      input.accept = 'image/jpeg,image/png,image/webp';
      input.multiple = true;
      input.dataset.color = color;

      const status = document.createElement('p');
      status.textContent = 'Фотографии не выбраны';

      input.addEventListener('change', () => {
        status.textContent = input.files.length
          ? 'Выбрано фотографий: ' + input.files.length
          : 'Фотографии не выбраны';
      });

      block.appendChild(label);
      block.appendChild(input);
      block.appendChild(status);

      colorUploads.appendChild(block);
    });
  }

  colorsInput.addEventListener('change', renderColorUploads);

  $('#add').onsubmit = async e => {
    e.preventDefault();

    const button = e.target.querySelector('button[type="submit"]');
    const status = $('#product_upload_status');
    const files = Array.from($('#product_image').files);

    if(!files.length){
      alert('Выберите основные фотографии товара');
      return;
    }

    button.disabled = true;

    async function uploadFiles(files, label){
      const urls = [];

      for(let i = 0; i < files.length; i++){
        status.textContent =
          `${label}: загружаем ${i + 1} из ${files.length}...`;

        const fd = new FormData();
        fd.append('file', files[i]);

        const response = await fetch(
          '/api/admin/design/upload?kind=image',
          {
            method: 'POST',
            headers: {
              'X-Telegram-Init-Data': tg?.initData || ''
            },
            body: fd
          }
        );

        const uploaded = await response.json();

        if(!response.ok){
          throw Error(uploaded.detail || 'Ошибка загрузки фотографии');
        }

        urls.push(uploaded.url);
      }

      return urls;
    }

    try{
      const imageUrls = await uploadFiles(
        files,
        'Основные фотографии'
      );

      const colorImages = {};

      const colorInputs = colorUploads.querySelectorAll(
        'input[type="file"]'
      );

      for(const input of colorInputs){
        const color = input.dataset.color;
        const colorFiles = Array.from(input.files);

        if(!colorFiles.length) continue;

        colorImages[color] = await uploadFiles(
          colorFiles,
          'Цвет ' + color
        );
      }

      status.textContent = 'Фотографии загружены. Создаём товар...';

      const f = new FormData(e.target);
      const d = Object.fromEntries(f);

      d.price = Number(d.price);
      d.stock = Number(d.stock);

      d.image_urls = imageUrls;
      d.image_url = imageUrls[0];
      d.color_images = colorImages;

      await api('/admin/products', {
        method: 'POST',
        body: JSON.stringify(d)
      });

      alert('Товар успешно создан!');
      await products();

    }catch(err){
      alert(err.message);
      status.textContent = 'Ошибка: ' + err.message;
      button.disabled = false;
    }
  };
}


window.deleteProduct = async function(id) {
  if (!confirm('Вы действительно хотите удалить этот товар?')) {
    return;
  }

  try {
    await api(`/admin/products/${id}`, {
      method: 'DELETE'
    });

    alert('Товар успешно удалён');

    await products();

  } catch (e) {
    alert('Ошибка удаления: ' + e.message);
  }
};


async function orders(){
  let a = await api('/admin/orders');

  $('#content').innerHTML = `
    <div class="panel">
      <table>
        <tr>
          <th>Заказ</th>
          <th>Клиент</th>
          <th>Телефон</th>
          <th>Товары и варианты</th>
          <th>Сумма</th>
          <th>Статус</th>
          <th>Дата</th>
        </tr>

        ${a.map(o => `
          <tr>
            <td>
              #${o.id}
              <br><small>${o.delivery_method === 'air' ? 'Авиа' : 'Авто'}</small>
              <br><small>Вес: ${o.delivery_weight || 0} г</small>
              <br><small>Карго: ${fmt(o.delivery_cost || 0)}</small>
              <br><small>${o.delivery_payment_status || 'Ожидает расчёта'}</small>

              <input
                class="field"
                type="number"
                min="1"
                placeholder="Вес в граммах"
                id="weight-${o.id}"
              >

              <button onclick="calculateDelivery(${o.id})">
                Рассчитать
              </button>
            </td>

            <td>
              ${o.customer_name}
              <br><small>${o.telegram_id}</small>
            </td>

            <td>${o.phone}</td>

            <td>
              ${(o.items || []).map(item => `
                <div style="padding:8px 0;border-bottom:1px solid #444">
                  <strong>${item.title}</strong>
                  <br>Количество: ${item.quantity}
                  <br>Размер: ${item.size || 'Не выбран'}
                  <br>Цвет: ${item.color || 'Не выбран'}
                </div>
              `).join('')}
            </td>

            <td>${fmt(o.total)}</td>

            <td>
              <select onchange="setStatus(${o.id},this.value)">
                ${['Новый','Подтверждён','Собирается','Отправлен','Доставлен','Отменён'].map(s =>
                  `<option ${o.status===s?'selected':''}>${s}</option>`
                ).join('')}
              </select>
            </td>

            <td>
              ${o.created_at ? new Date(o.created_at).toLocaleString('ru-RU') : ''}
            </td>
          </tr>
        `).join('')}
      </table>
    </div>
  `;
}


async function calculateDelivery(id){
  const weight = Number($(`#weight-${id}`).value);

  if(!weight || weight < 1){
    return alert('Введите вес в граммах');
  }

  try{
    const result = await api(`/admin/orders/${id}/delivery-weight`, {
      method: 'PATCH',
      body: JSON.stringify({
        delivery_weight: weight
      })
    });

    alert(
      'Вес: ' + result.delivery_weight + ' г\n' +
      'Стоимость доставки: ' + fmt(result.delivery_cost)
    );

    await orders();

  }catch(e){
    alert(e.message);
  }
}

window.setStatus=async(id,status)=>{await api(`/admin/orders/${id}/status`,{method:'PATCH',body:JSON.stringify({status})});alert('Статус обновлён')};
async function analytics(){let a=await api('/admin/analytics');$('#content').innerHTML=`<div class="panel"><h3>Продажи за последние 30 дней</h3><table><tr><th>Дата</th><th>Заказы</th><th>Сумма заказов</th></tr>${a.map(x=>`<tr><td>${x.date}</td><td>${x.orders}</td><td>${fmt(x.sales)}</td></tr>`).join('')}</table></div>`}
document.querySelectorAll('aside button').forEach(b=>{
  b.onclick=()=>page(b.dataset.page);
});

$('#refresh').onclick=()=>{
  const active=document.querySelector('aside button[style*="rgb"]');
  page(active?.dataset.page || 'overview');
};

async function design(){
 const d=await api('/admin/design');

 $('#content').innerHTML=`
 <div class="panel">
  <h3>🎨 Визуальный стиль</h3>

  <label>Цвет фона</label>
  <input type="color" id="d_bg" value="${d.design_bg||'#101010'}">

  <label>Цвет карточек</label>
  <input type="color" id="d_card" value="${d.design_card||'#191919'}">

  <label>Цвет текста</label>
  <input type="color" id="d_text" value="${d.design_text||'#ffffff'}">

  <label>Акцентный цвет</label>
  <input type="color" id="d_accent" value="${d.design_accent||'#d7b77a'}">

  <label>Приглушённый текст</label>
  <input type="color" id="d_muted" value="${d.design_muted||'#929292'}">
 </div>

 <div class="panel">
  <h3>🎬 Видеообои</h3>
  <p>Загрузите фоновое видео MP4. Максимум 50 МБ.</p>
  <input type="file" id="d_video_file" accept="video/mp4">
  <button class="action" onclick="uploadDesign('video')">
   Загрузить видео
  </button>
  <p id="video_status">${d.design_video?'Видео загружено':'Видео не установлено'}</p>
  <input id="d_video" value="${d.design_video||''}" placeholder="URL видео">
  <label>Затемнение видео</label>
  <input type="range" id="d_overlay" min="0" max="90" value="${d.design_overlay||'35'}">
 </div>

 <div class="panel">
  <h3>🖼 Баннер</h3>
  <input type="file" id="d_image_file" accept="image/*">
  <button class="action" onclick="uploadDesign('image')">
   Загрузить баннер
  </button>
  <p id="image_status">${d.design_banner?'Баннер загружен':'Баннер не установлен'}</p>
  <input id="d_banner" value="${d.design_banner||''}" placeholder="URL баннера">
 </div>

 <div class="panel">
  <h3>Логотип</h3>
  <input id="d_logo" value="${d.design_logo||''}" placeholder="Название магазина">
 </div>

 <div class="panel">
  <button class="action" onclick="saveDesign()">
   Сохранить и опубликовать
  </button>
 </div>`;
}

window.uploadDesign=async function(kind){
 const input=kind==='video'?'d_video_file':'d_image_file';
 const file=$('#'+input).files[0];
 if(!file)return alert('Сначала выберите файл');

 const status=$('#'+(kind==='video'?'video_status':'image_status'));
 status.textContent='Загрузка...';

 try{
  const fd=new FormData();
  fd.append('file',file);

  const response=await fetch('/api/admin/design/upload?kind='+kind,{
   method:'POST',
   headers:{'X-Telegram-Init-Data':tg?.initData||''},
   body:fd
  });

  const data=await response.json();
  if(!response.ok)throw Error(data.detail||'Ошибка загрузки');

  if(kind==='video')$('#d_video').value=data.url;
  else $('#d_banner').value=data.url;

  status.textContent='Загружено успешно';
 }catch(e){
  status.textContent=e.message;
  alert(e.message);
 }
};

window.saveDesign=async function(){
 const data={
  design_bg:$('#d_bg').value,
  design_card:$('#d_card').value,
  design_text:$('#d_text').value,
  design_accent:$('#d_accent').value,
  design_muted:$('#d_muted').value,
  design_video:$('#d_video').value,
  design_banner:$('#d_banner').value,
  design_logo:$('#d_logo').value,
  design_overlay:$('#d_overlay').value
 };

 try{
  await api('/admin/design',{
   method:'PUT',
   body:JSON.stringify(data)
  });
  alert('Дизайн успешно опубликован!');
 }catch(e){
  alert(e.message);
 }
};
async function payment(){
  const [details, promos] = await Promise.all([
    api('/admin/payment-details'),
    api('/admin/promos')
  ]);

  $('#content').innerHTML = `
    <div class="panel">
      <h3>Реквизиты для оплаты</h3>

      <label>Номер карты</label>
      <input id="pay_card" value="${details.card || ''}" placeholder="Номер карты">

      <label>Имя получателя</label>
      <input id="pay_holder" value="${details.holder || ''}" placeholder="Имя и фамилия">

      <label>Банк</label>
      <input id="pay_bank" value="${details.bank || ''}" placeholder="Название банка">

      <button class="action" id="save_payment">Сохранить реквизиты</button>
    </div>

    <div class="panel">
      <h3>Создать промокод</h3>

      <form id="promo_form">
        <input name="code" placeholder="Например VELTO10" required>

        <select name="discount_type">
          <option value="percent">Скидка в процентах</option>
          <option value="fixed">Фиксированная скидка</option>
        </select>

        <input name="discount_value" type="number" min="1" placeholder="Размер скидки" required>

        <input name="max_uses" type="number" min="0" value="0" placeholder="Лимит использований">

        <button class="action" type="submit">Создать промокод</button>
      </form>
    </div>

    <div class="panel">
      <h3>Список промокодов</h3>

      <table>
        <tr>
          <th>Код</th>
          <th>Скидка</th>
          <th>Использовано</th>
          <th>Статус</th>
          <th></th>
        </tr>

        ${promos.map(p => `
          <tr>
            <td>${p.code}</td>
            <td>${p.discount_type === 'percent' ? p.discount_value + '%' : fmt(p.discount_value)}</td>
            <td>${p.used_count}${p.max_uses ? ' / ' + p.max_uses : ''}</td>
            <td>${p.active ? 'Активен' : 'Отключён'}</td>
            <td>
              <button onclick="togglePromo(${p.id},${!p.active})">
                ${p.active ? 'Отключить' : 'Включить'}
              </button>
            </td>
          </tr>
        `).join('')}
      </table>
    </div>

<div class="panel">
  <h3>Проверка первоначальной оплаты</h3>
  <div id="payment_checks">Загрузка заказов...</div>
</div>

<div class="panel">
  <h3>Проверка оплаты карго</h3>
  <div id="delivery_payment_checks">Загрузка чеков карго...</div>
</div>
  `;

  $('#save_payment').onclick = async () => {
    await api('/admin/payment-details', {
      method: 'PUT',
      body: JSON.stringify({
        card: $('#pay_card').value,
        holder: $('#pay_holder').value,
        bank: $('#pay_bank').value
      })
    });

    alert('Реквизиты сохранены');
  };

  $('#promo_form').onsubmit = async e => {
    e.preventDefault();

    const data = Object.fromEntries(new FormData(e.target));

    data.discount_value = Number(data.discount_value);
    data.max_uses = Number(data.max_uses);

    try {
      await api('/admin/promos', {
        method: 'POST',
        body: JSON.stringify(data)
      });

      alert('Промокод создан');
      await payment();

    } catch (error) {
      alert(error.message);
    }
  };
  await loadPaymentChecks();
}

window.togglePromo = async (id, active) => {
  try {
    await api('/admin/promos/' + id, {
      method: 'PATCH',
      body: JSON.stringify({active})
    });

    await payment();

  } catch (error) {
    alert(error.message);
  }
};

async function loadPaymentChecks() {
  const container = $('#payment_checks');
  const deliveryContainer = $('#delivery_payment_checks');

  try {
    const orders = await api('/admin/orders');

    // Первоначальная оплата — оставляем прежнюю логику
    const pending = orders.filter(o =>
      o.has_payment_proof &&
      o.payment_status !== 'Оплачено' &&
      o.payment_status !== 'Отклонено'
    );

    if (!pending.length) {
      container.innerHTML = '<p>Новых чеков на проверку нет.</p>';
    } else {
      container.innerHTML = pending.map(o => `
        <div class="panel">
          <h3>Заказ №${o.id}</h3>
          <p>Клиент: ${o.customer_name}</p>
          <p>Телефон: ${o.phone}</p>
          <p>Сумма: ${fmt(o.total)}</p>
          <p>Статус оплаты: ${o.payment_status}</p>

          <button class="action" onclick="viewPaymentProof(${o.id})">
            Посмотреть чек
          </button>

          <div id="proof_${o.id}"></div>

          <button onclick="updatePayment(${o.id}, 'Оплачено')">
            Подтвердить оплату
          </button>

          <button onclick="updatePayment(${o.id}, 'Отклонено')">
            Отклонить чек
          </button>
        </div>
      `).join('');
    }

    // Отдельная проверка оплаты карго
    const deliveryPending = orders.filter(o =>
      o.has_delivery_payment_proof &&
      o.delivery_payment_status !== 'Оплачено' &&
      o.delivery_payment_status !== 'Отклонено'
    );

    if (!deliveryPending.length) {
      deliveryContainer.innerHTML =
        '<p>Новых чеков карго на проверку нет.</p>';
    } else {
      deliveryContainer.innerHTML = deliveryPending.map(o => `
        <div class="panel">
          <h3>Заказ №${o.id}</h3>
          <p>Клиент: ${o.customer_name}</p>
          <p>Телефон: ${o.phone}</p>
          <p>Стоимость карго: ${fmt(o.delivery_cost || 0)}</p>
          <p>Вес: ${o.delivery_weight || 0} г</p>
          <p>Статус оплаты карго:
            <strong>${o.delivery_payment_status}</strong>
          </p>

          <button class="action"
            onclick="viewDeliveryPaymentProof(${o.id})">
            Посмотреть чек карго
          </button>

          <div id="delivery_proof_${o.id}"></div>

          <button onclick="updateDeliveryPayment(${o.id}, 'Оплачено')">
            Подтвердить оплату карго
          </button>

          <button onclick="updateDeliveryPayment(${o.id}, 'Отклонено')">
            Отклонить чек карго
          </button>
        </div>
      `).join('');
    }

  } catch (e) {
    if (container) {
      container.textContent = 'Ошибка: ' + e.message;
    }

    if (deliveryContainer) {
      deliveryContainer.textContent = 'Ошибка: ' + e.message;
    }
  }
}


window.updatePayment = async (id, status) => {
  const question = status === 'Оплачено'
    ? 'Подтвердить получение оплаты?'
    : 'Отклонить этот чек?';

  if(!confirm(question)) return;

  try {
    await api('/admin/orders/' + id + '/payment', {
      method: 'PATCH',
      body: JSON.stringify({
        payment_status: status
      })
    });

    alert('Статус оплаты обновлён');
    await loadPaymentChecks();

  } catch(e) {
    alert(e.message);
  }
};


window.viewPaymentProof = async id => {
  try {
    const response = await fetch(
      '/api/admin/orders/' + id + '/payment-proof',
      { headers: H }
    );

    if (!response.ok) {
      throw Error('Не удалось открыть первоначальный чек');
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);

    const area = $('#proof_' + id);
    if (!area) {
      URL.revokeObjectURL(url);
      throw Error('Область просмотра чека не найдена');
    }

    area.innerHTML = '';

    const img = document.createElement('img');
    img.src = url;
    img.alt = 'Чек первоначальной оплаты';
    img.style.maxWidth = '100%';
    img.style.maxHeight = '400px';
    img.style.marginTop = '12px';
    img.style.borderRadius = '12px';

    area.appendChild(img);

  } catch (e) {
    alert(e.message);
  }
};


window.viewDeliveryPaymentProof = async id => {
  try {
    const response = await fetch(
      '/api/admin/orders/' + id + '/delivery-payment-proof',
      { headers: H }
    );

    if (!response.ok) {
      throw Error('Не удалось открыть чек карго');
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);

    const area = $('#delivery_proof_' + id);
    area.innerHTML = '';

    const img = document.createElement('img');
    img.src = url;
    img.style.maxWidth = '100%';
    img.style.maxHeight = '400px';
    img.style.marginTop = '12px';

    area.appendChild(img);

  } catch (e) {
    alert(e.message);
  }
};

window.updateDeliveryPayment = async (id, status) => {
  const question = status === 'Оплачено'
    ? 'Подтвердить получение оплаты карго?'
    : 'Отклонить чек оплаты карго?';

  if (!confirm(question)) return;

  try {
    await api('/admin/orders/' + id + '/delivery-payment', {
      method: 'PATCH',
      body: JSON.stringify({
        delivery_payment_status: status
      })
    });

    alert('Статус оплаты карго обновлён');

    await loadPaymentChecks();

  } catch (e) {
    alert(e.message);
  }
};
page('overview');