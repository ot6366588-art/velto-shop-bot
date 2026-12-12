
const T=Telegram.WebApp,$=s=>document.querySelector(s);
T.ready();T.expand();try{T.disableVerticalSwipes()}catch(e){}
if(T.colorScheme==='dark')document.documentElement.dataset.t='dark';
const hap=t=>{try{T.HapticFeedback.impactOccurred(t||'light')}catch(e){}};
const m=n=>(+n||0).toLocaleString('ru-RU').replace(/\u00a0/g,' ')+' сум';
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const P={home:'<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/>',orders:'<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>',box:'<path d="M21 8l-9-5-9 5v8l9 5 9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/>',plus:'<path d="M12 5v14M5 12h14"/>',search:'<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',phone:'<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/>',image:'<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="10" r="2"/><path d="M21 16l-5-5-9 9"/>'};
const ic=n=>`<svg viewBox="0 0 24 24">${P[n]}</svg>`;
const ST={wait:['Ожидает оплату','wa'],review:['Проверка оплаты','ac'],paid:['Оплачен','ok'],work:['В обработке','ac'],sent:['Отправлен','ac'],done:['Доставлен','ok'],cancel:['Отменён','er'],other:['Другой','mu']};
const NEXT={wait:['Подтвердить оплату','Оплачено'],review:['Подтвердить оплату','Оплачено'],paid:['Взять в обработку','В обработке'],work:['Отметить отправленным','Отправлен'],sent:['Отметить доставленным','Доставлен']};

async function api(p,o={}){
    const h={'X-Telegram-Init-Data':T.initData};
    let b=o.body;
    if(o.json){
        h['Content-Type']='application/json';
        b=JSON.stringify(o.json);
    }
    const r=await fetch(p,{method:o.method,body:b,headers:h});
    if(!r.ok){
        const t=(await r.text().catch(()=>'')).slice(0,160);
        throw new Error(r.status==403?'Нет доступа':r.status==401?'Откройте панель из Telegram':t||'Ошибка '+r.status);
    }
    return(r.headers.get('content-type')||'').includes('json')?r.json():r;
}

let tt;
function toast(t,k){
    const e=$('#toast');
    e.textContent=t;
    e.className='on '+(k||'');
    clearTimeout(tt);
    tt=setTimeout(()=>e.className='',2600);
    if(k=='er')try{T.HapticFeedback.notificationOccurred('error')}catch(x){}
}

const cv=$('#fx'),cx=cv.getContext('2d');
let PT=[],run=0;

function boom(){
    cv.width=innerWidth;
    cv.height=innerHeight;
    for(let i=0;i<80;i++)PT.push({
        x:cv.width/2,y:cv.height*.62,
        vx:(Math.random()-.5)*13,vy:-Math.random()*15-4,
        r:Math.random()*5+3,
        c:['#007AFF','#34C759','#FF9F0A','#BF5AF2','#FF375F'][i%5],
        l:1
    });
    if(!run){run=1;tick()}
}

function tick(){
    cx.clearRect(0,0,cv.width,cv.height);
    PT=PT.filter(p=>p.l>0);
    PT.forEach(p=>{
        p.x+=p.vx;p.y+=p.vy;p.vy+=.45;p.l-=.014;
        cx.globalAlpha=Math.max(p.l,0);
        cx.fillStyle=p.c;
        cx.fillRect(p.x,p.y,p.r,p.r*1.6);
    });
    if(PT.length)requestAnimationFrame(tick);
    else run=0;
}

function cnt(el){
    const to=+el.dataset.n,f=el.dataset.f=='m',t0=performance.now();
    (function st(t){
        const k=Math.min((t-t0)/900,1),v=Math.round(to*(1-Math.pow(1-k,3)));
        el.textContent=f?m(v):v.toLocaleString('ru-RU');
        if(k<1)requestAnimationFrame(st);
    })(t0);
}

document.addEventListener('pointerdown',e=>{
    const b=e.target.closest('.btn');
    if(b){
        const r=b.getBoundingClientRect(),s=document.createElement('s');
        s.style.cssText=`left:${e.clientX-r.left}px;top:${e.clientY-r.top}px`;
        b.append(s);
        setTimeout(()=>s.remove(),600);
    }
});

const sure=(b,t,f)=>{
    if(b.dataset.s){f();return}
    b.dataset.s=1;
    const o=b.textContent;
    b.textContent=t;
    b.classList.add('arm');
    hap('medium');
    setTimeout(()=>{
        delete b.dataset.s;
        b.textContent=o;
        b.classList.remove('arm');
    },3000);
};

const stag=v=>v.querySelectorAll('.rise').forEach((e,i)=>e.style.setProperty('--i',Math.min(i,14)));

function sheet(h){
    $('#sbody').innerHTML=h;
    $('#sheet').classList.add('on');
    $('#sheet .card').scrollTop=0;
    try{T.BackButton.show()}catch(e){}
    hap();
}

function closeSheet(){
    $('#sheet').classList.remove('on');
    try{T.BackButton.hide()}catch(e){}
}

try{T.BackButton.onClick(closeSheet)}catch(e){}
$('#sheet').onclick=e=>{if(e.target.id=='sheet')closeSheet()};

const rowO=o=>{
    const s=ST[o.stage]||ST.other;
    return`<div class="row rise" data-o="${o.id}">
        <div class="av">#${o.id}</div>
        <div class="gr">
            <b>${esc(o.customer_name)}</b>
            <small>${esc((o.created_at||'').slice(0,16).replace('T',' '))} · ${esc(o.payment_method||'—')}</small>
        </div>
        <div class="rt">
            <b>${m(o.total)}</b>
            <span class="bd b-${s[1]}">${s[0]}</span>
        </div>
    </div>`;
};

const bindRows=v=>v.querySelectorAll('[data-o]').forEach(r=>r.onclick=()=>openOrder(+r.dataset.o));

let ORD=[],FL='all',Q='',PR=[],cur=-1,busy=0;

async function openOrder(id){
    let tar={};
    try{
        [ORD,tar]=await Promise.all([
            api('/api/admin/x/orders'),
            api('/api/admin/settings')
        ]);
    }catch(e){
        return toast(e.message,'er');
    }

    const o=ORD.find(x=>x.id==id);
    if(!o)return toast('Заказ не найден','er');

    const s=ST[o.stage]||ST.other,n=NEXT[o.stage],cs=o.cstage;
    const air=+tar.air_rate_100g||15000,auto=+tar.auto_rate_100g||12000;

    sheet(`<div class="sh-h">
        <div><small>Заказ</small><h2>#${o.id}</h2></div>
        <span class="bd b-${s[1]}">${s[0]}</span>
    </div>
    <div class="blk">
        <small>Покупатель</small>
        <b>${esc(o.customer_name)}</b>
        <a href="tel:${esc(o.phone)}">${ic('phone')}${esc(o.phone)}</a>
        <div>${esc(o.address)}</div>
    </div>
    <div class="blk">
        <small>Состав заказа</small>
        <div class="pre">${esc(o.items)}</div>
        <div class="kv"><span>Сумма товара</span><b>${m(o.total)}</b></div>
        <div class="kv"><span>Способ оплаты</span><b>${esc(o.payment_method||'—')}</b></div>
    </div>
    <div class="blk">
        <small>Подтверждение оплаты</small>
        <div class="two">
            ${o.has_receipt?'<button class="btn ghost" data-r="goods">Чек товара</button>':'<span class="mu">Чека товара нет</span>'}
            ${o.has_cargo_receipt?'<button class="btn ghost" data-r="cargo">Чек карго</button>':''}
        </div>
        <img id="rcp" class="rcp" alt="">
    </div>
    <div class="blk">
        <small>Карго: ${esc(o.cargo_status&&o.cargo_status!='not_set'?o.cargo_status:'не назначено')}</small>
        <div class="calc">
            <input id="w" inputmode="numeric" placeholder="Вес, г">
            <select id="md">
                <option value="${air}">Авиа · ${m(air)}/100 г</option>
                <option value="${auto}">Авто · ${m(auto)}/100 г</option>
            </select>
        </div>
        <div class="calc">
            <input id="ca" inputmode="numeric" placeholder="Стоимость карго, сум" value="${o.cargo_amount||''}">
            <button class="btn ghost" id="sv">Назначить</button>
        </div>
        ${cs=='wait'||cs=='review'?'<button class="btn ok" id="cp">Подтвердить оплату карго</button>':''}
    </div>
    ${n?`<button class="btn pri" id="nx">${n[0]}</button>`:''}
    ${o.stage!='cancel'&&o.stage!='done'?'<button class="btn dng" id="cx">Отменить заказ</button>':''}`);

    const q=x=>$('#sbody').querySelector(x);

    // Store receipt preview separately so image/PDF/other formats can be displayed.
    let receiptUrl='';

    const calc=()=>{
        const w=Number(q('#w').value);
        const rate=Number(q('#md').value);
        if(Number.isFinite(w)&&w>0&&rate>0){
            // Charge the full rate for every started 100 g.
            q('#ca').value=Math.ceil(w/100)*rate;
        }
    };

    q('#w').oninput=calc;
    q('#md').onchange=calc;

    const upd=async(p,ok,fx)=>{
        try{
            await api('/api/admin/x/order',{
                method:'POST',
                json:Object.assign({order_id:o.id},p)
            });
            toast(ok,'ok');
            hap('medium');
            if(fx)boom();
            closeSheet();
            go(cur,1);
        }catch(e){
            toast(e.message,'er');
        }
    };

    $('#sbody').querySelectorAll('[data-r]').forEach(b=>b.onclick=async()=>{
        try{
            const r=await api(`/api/admin/x/receipt/${o.id}/${b.dataset.r}`);
            const blob=await r.blob();
            const mime=(blob.type||r.headers.get('content-type')||'').toLowerCase();

            if(receiptUrl)URL.revokeObjectURL(receiptUrl);
            receiptUrl=URL.createObjectURL(blob);

            const original=q('#rcp');
            const box=original.parentElement;
            let view=box.querySelector('#receipt-view');

            if(!view){
                view=document.createElement('div');
                view.id='receipt-view';
                box.appendChild(view);
            }

            view.replaceChildren();

            if(mime.startsWith('image/')){
                const img=document.createElement('img');
                img.src=receiptUrl;
                img.alt='Чек оплаты';
                img.style.cssText='display:block;width:100%;border-radius:14px;margin-top:10px';
                view.appendChild(img);
            }else if(mime.includes('pdf')){
                const frame=document.createElement('iframe');
                frame.src=receiptUrl;
                frame.title='Чек оплаты';
                frame.style.cssText='display:block;width:100%;height:65vh;border:0;border-radius:14px;margin-top:10px';
                view.appendChild(frame);
            }else{
                const link=document.createElement('a');
                link.href=receiptUrl;
                link.download=`receipt-${o.id}-${b.dataset.r}`;
                link.textContent='Скачать чек';
                link.className='btn ghost';
                link.style.display='block';
                view.appendChild(link);
            }
        }catch(e){
            toast(e.message,'er');
        }
    });

    q('#sv').onclick=()=>{
        const v=q('#ca').value.trim();
        if(v===''||+v<0||!Number.isFinite(+v)){
            return toast('Введите стоимость карго числом','er');
        }
        upd({cargo_amount:+v},'Карго назначено');
    };

    if(q('#cp'))q('#cp').onclick=()=>upd(
        {cargo_status:'Оплачено'},
        'Оплата карго подтверждена',
        1
    );

    if(q('#nx'))q('#nx').onclick=()=>upd(
        {status:n[1]},
        n[1],
        1
    );

    if(q('#cx'))q('#cx').onclick=e=>sure(
        e.target,
        'Нажмите ещё раз для отмены',
        ()=>upd({status:'Отменён'},'Заказ отменён')
    );
}

function pform(id){
    const p=PR.find(x=>x.id==id)||{};

    sheet(`<div class="sh-h"><h2>${id?'Редактировать товар':'Новый товар'}</h2></div>
    <label>
        <input type="file" id="pf" accept="image/*" hidden>
        <div class="ph big" id="pv" ${p.photo?`style="background-image:url(${p.photo})"`:''}>
            ${ic('image')}<small>Нажмите, чтобы выбрать фото</small>
        </div>
    </label>
    <input id="n1" placeholder="Название по-русски" value="${esc(p.name_ru)}">
    <input id="n2" placeholder="Nomi o‘zbekcha" value="${esc(p.name_uz)}">
    <div class="two">
        <input id="pr" inputmode="numeric" placeholder="Цена, сум" value="${p.price||''}">
        <input id="st" inputmode="numeric" placeholder="Остаток, шт" value="${p.stock==null?'':p.stock}">
    </div>
    <input id="sz" placeholder="Размеры через запятую: S,M,L,XL" value="${esc((p.sizes||[]).join(','))}">
    <button class="btn pri" id="ps">Сохранить</button>
    ${id?`<button class="btn ${p.active?'dng':'ok'}" id="pt">${p.active?'Скрыть из каталога':'Вернуть в каталог'}</button>`:''}`);

    $('#pf').onchange=e=>{
        const f=e.target.files[0];
        if(!f)return;
        if(!f.type.startsWith('image/')||f.size>8e6){
            e.target.value='';
            return toast('Нужно фото до 8 МБ','er');
        }
        $('#pv').style.backgroundImage=`url(${URL.createObjectURL(f)})`;
    };

    $('#ps').onclick=async()=>{
        const g=i=>$('#'+i).value.trim(),pr=+g('pr'),st=+g('st');

        if(!g('n1')||!g('n2')||!(pr>=1)||g('st')===''||!(st>=0)||!g('sz')){
            return toast('Заполните названия, цену, остаток и размеры','er');
        }

        const f=new FormData();
        f.append('id',id||0);
        f.append('name_ru',g('n1'));
        f.append('name_uz',g('n2'));
        f.append('price',pr);
        f.append('stock',st);
        f.append('sizes',g('sz').toUpperCase().replace(/\s+/g,''));

        const ph=$('#pf').files[0];
        if(ph)f.append('photo',ph);

        try{
            await api('/api/admin/product',{method:'POST',body:f});
            toast('Товар сохранён','ok');
            boom();
            closeSheet();
            go(cur,1);
        }catch(e){
            toast(e.message,'er');
        }
    };

    if($('#pt'))$('#pt').onclick=e=>sure(
        e.target,
        'Нажмите ещё раз',
        async()=>{
            try{
                await api(`/api/admin/x/product/${id}/active`,{
                    method:'POST',
                    json:{active:!p.active}
                });
                toast(p.active?'Товар скрыт':'Товар снова в каталоге','ok');
                closeSheet();
                go(cur,1);
            }catch(x){
                toast(x.message,'er');
            }
        }
    );
}

const V={
    async home(v){
        const s=await api('/api/admin/x/stats');
        const u=(T.initDataUnsafe||{}).user||{},h=new Date().getHours();

        $('#hello').textContent=(h<6?'Доброй ночи':h<12?'Доброе утро':h<18?'Добрый день':'Добрый вечер')+(u.first_name?', '+u.first_name:'');

        const C=[
            ['Всего заказов',s.orders],
            ['Новые за 24 часа',s.new],
            ['Ждут оплаты',s.waiting],
            ['Товаров в каталоге',s.products],
            ['Мало на складе',s.low]
        ];

        v.innerHTML=`<div class="hero rise">
            <small>Общая сумма заказов</small>
            <b data-n="${s.sum_all}" data-f="m">0</b>
            <span>Из них оплачено: ${m(s.sum_paid)}</span>
        </div>
        <div class="grid">
            ${C.map(c=>`<div class="stat rise${c[0]=='Мало на складе'&&c[1]?' warn':''}">
                <small>${c[0]}</small><b data-n="${c[1]}">0</b>
            </div>`).join('')}
        </div>
        <h3 class="rise">Последние заказы</h3>
        ${s.recent.length?s.recent.map(rowO).join(''):'<div class="empty rise">Заказов пока нет. Новые появятся здесь.</div>'}`;

        v.querySelectorAll('[data-n]').forEach(cnt);
        bindRows(v);
    },

    async orders(v){
        ORD=await api('/api/admin/x/orders');
        const ks=Object.keys(ST).filter(k=>k!='other');

        v.innerHTML=`<div class="srch rise">
            ${ic('search')}
            <input id="q" inputmode="numeric" placeholder="Поиск по номеру заказа" value="${esc(Q)}">
        </div>
        <div class="chips rise" id="ch">
            <button data-k="all">Все</button>
            ${ks.map(k=>`<button data-k="${k}">${ST[k][0]}</button>`).join('')}
        </div>
        <div id="ol"></div>`;

        const draw=()=>{
            $('#ch').querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.k==FL));

            const l=ORD.filter(o=>(FL=='all'||o.stage==FL)&&(!Q||String(o.id).includes(Q.replace('#',''))));

            $('#ol').innerHTML=l.length?l.map(rowO).join(''):'<div class="empty rise">Ничего не найдено. Измените поиск или фильтр.</div>';
            stag($('#ol'));
            bindRows($('#ol'));
        };

        $('#q').oninput=e=>{Q=e.target.value.trim();draw()};
        $('#ch').onclick=e=>{
            const b=e.target.closest('button');
            if(b){FL=b.dataset.k;hap();draw()}
        };
        draw();
    },

    async products(v){
        PR=await api('/api/admin/x/products');

        v.innerHTML=`<div class="srch rise">
            ${ic('search')}
            <input id="pq" placeholder="Поиск товара">
        </div>
        <div class="pg" id="pl"></div>
        <button class="fab" id="add" aria-label="Добавить товар">${ic('plus')}</button>`;

        const draw=()=>{
            const k=$('#pq').value.toLowerCase();
            const l=PR.filter(p=>(p.name_ru+p.name_uz).toLowerCase().includes(k));

            $('#pl').innerHTML=l.length?l.map(p=>`<div class="pc rise${p.active?'':' off'}" data-p="${p.id}">
                <div class="ph" ${p.photo?`style="background-image:url(${p.photo})"`:''}>
                    ${p.photo?'':ic('image')}
                </div>
                <b>${esc(p.name_ru)}</b>
                <small>${m(p.price)}</small>
                <span class="bd ${!p.active?'b-mu':p.stock<=3?'b-wa':'b-ok'}">
                    ${!p.active?'Скрыт':p.stock+' шт'}
                </span>
            </div>`).join(''):'<div class="empty rise" style="grid-column:1/-1">Товаров нет. Нажмите «+», чтобы добавить первый.</div>';

            stag($('#pl'));
            $('#pl').querySelectorAll('.pc').forEach(c=>c.onclick=()=>pform(+c.dataset.p));
        };

        $('#pq').oninput=draw;
        $('#add').onclick=()=>pform(0);
        draw();
    }
};

const TABS=[
    ['home','Обзор','home'],
    ['orders','Заказы','orders'],
    ['products','Товары','box']
];

const SK='<div class="sk"></div>'.repeat(4);

$('#nav').innerHTML='<i></i>'+TABS.map((t,i)=>`<button data-i="${i}">${ic(t[2])}<span>${t[1]}</span></button>`).join('');

$('#nav').onclick=e=>{
    const b=e.target.closest('button');
    if(b)go(+b.dataset.i);
};

$('#refresh').onclick=()=>go(cur<0?0:cur,1);

async function go(i,force){
    if(busy||(i===cur&&!force))return;

    busy=1;
    const v=$('#view');
    v.classList.add('lv');
    await new Promise(r=>setTimeout(r,150));
    cur=i;

    $('#nav').style.setProperty('--x',i);
    document.querySelectorAll('#nav button').forEach((b,k)=>b.classList.toggle('on',k===i));
    $('#title').textContent=TABS[i][1];
    v.innerHTML=SK;
    v.classList.remove('lv');
    hap();

    try{
        await V[TABS[i][0]](v);
    }catch(e){
        v.innerHTML=`<div class="empty rise">${esc(e.message)}<button class="btn ghost" id="rt">Повторить</button></div>`;
        $('#rt').onclick=()=>go(i,1);
    }

    stag(v);
    busy=0;
}

if(!T.initData){
    $('#view').innerHTML='<div class="empty">Откройте панель из Telegram: кнопка «Админ-панель» в чате с ботом.</div>';
}else{
    go(0);
}
