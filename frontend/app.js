const apiBase = (() => {
  if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') return 'http://localhost:8002';
  return '';
})();
const cartBase = (() => { if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') return 'http://localhost:8003'; return ''; })();
const orderBase = (() => { if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') return 'http://localhost:8004'; return ''; })();

const money = new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND', maximumFractionDigits: 0 });
const ASSET_VERSION = 'v2';

function getImageForProduct(p){
  if (p.image_url) return p.image_url;
  const name = (p.name || '').toLowerCase();
  const slug = (p.slug || '').toLowerCase();
  const mapping = {
    // name-based
    'phone x': '/static/images/phone-x.jpg',
      'smartphone x': '/static/images/smartphone-x.jpg',
      'running shoes': '/static/images/running-shoes.jpg',
      'classic white t-shirt': '/static/images/classic-white-tshirt.jpg',
      'noise cancelling headphones': '/static/images/noise-cancelling-headphones.jpg',
      'clean code': '/static/images/clean-code.jpg',
      'the pragmatic programmer': '/static/images/the-pragmatic-programmer.jpg',
      // slug-based (in case API returns slug keys)
      'running-shoes': '/static/images/running-shoes.jpg',
      'classic-white-t-shirt': '/static/images/classic-white-tshirt.jpg',
      'smartphone-x': '/static/images/smartphone-x.jpg',
      'noise-cancelling-headphones': '/static/images/noise-cancelling-headphones.jpg',
      'clean-code': '/static/images/clean-code.jpg',
      'the-pragmatic-programmer': '/static/images/the-pragmatic-programmer.jpg',
  };
    // prefer mapping by product id if available (avoid ambiguous names)
    const idMap = {
      'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa': '/static/images/phone-x.jpg',
      '8c64f344-4bc3-458c-b8ad-f8e6eb01a4c8': '/static/images/smartphone-x.jpg',
    };
    if (p.id && idMap[String(p.id)]) return (location.origin || '') + idMap[String(p.id)] + '?v=' + ASSET_VERSION;
  let q = mapping[name] || (p.category_name ? p.category_name : '') || name || 'product';
  q = encodeURIComponent(q);
  // If mapping provides a full URL, return it directly. Otherwise use search fallback.
  try{
    const dec = decodeURIComponent(q);
    if (dec.startsWith('http')) return dec;
  }catch(e){/*ignore*/}
  // if mapping provided a local path (starts with /static), return absolute URL with cache-bust
  const mapped = mapping[name] || mapping[slug];
  if (mapped && mapped.startsWith('/static')){
    return (location.origin || '') + mapped + '?v=' + ASSET_VERSION;
  }
  const seed = encodeURIComponent(String(p.id || p.name || Math.random()));
  return `https://source.unsplash.com/640x360/?${q}&sig=${seed}`;
}

function makeCard(p){
  const div = document.createElement('div');
  div.className = 'card';
  const img = document.createElement('img'); img.className='product-img';
  img.alt = p.name || 'Product image';
  img.src = getImageForProduct(p);
  // if remote image fails (network/CORS), fall back to a local illustrative icon based on category
  img.onerror = function(){
    const cat = (p.category_name||p.name||'').toLowerCase();
    if (cat.includes('elect') || cat.includes('phone') || cat.includes('laptop')) this.src = '/static/images/placeholder-electronics.svg';
    else if (cat.includes('fashion') || cat.includes('sneak') || cat.includes('jacket') || cat.includes('t-shirt')) this.src = '/static/images/placeholder-fashion.svg';
    else if (cat.includes('home') || cat.includes('coffee') || cat.includes('blender')) this.src = '/static/images/placeholder-home.svg';
    else this.src = '/static/images/placeholder-default.svg';
  };
  const body = document.createElement('div'); body.className='card-body';
  const title = document.createElement('h3'); title.textContent = p.name || 'Product';
  const meta = document.createElement('div'); meta.className = 'meta'; meta.textContent = p.category_name ? p.category_name : `Mã: ${p.id || ''}`;
  const desc = document.createElement('div'); desc.textContent = p.description || '';
  const stock = document.createElement('div'); stock.className = 'meta'; stock.textContent = `Còn: ${p.stock || 0}`;
  const price = document.createElement('div'); price.className = 'price'; price.textContent = money.format(Number(p.price || 0));
  const btnRow = document.createElement('div'); btnRow.className='btn-row';
  const add = document.createElement('button'); add.className='btn primary'; add.textContent='Thêm vào giỏ';
  add.addEventListener('click', ()=> addToCart(p.id));
  const view = document.createElement('button'); view.className='btn'; view.textContent='Chi tiết';
  btnRow.appendChild(add); btnRow.appendChild(view);
  body.appendChild(title); body.appendChild(meta); body.appendChild(desc); body.appendChild(stock); body.appendChild(price); body.appendChild(btnRow);
  div.appendChild(img); div.appendChild(body);
  return div;
}

async function loadProducts(){
  const out = document.getElementById('products');
  const area = document.getElementById('products-area');
  out.innerHTML = '';
  const loading = document.createElement('div'); loading.style.display='flex'; loading.style.justifyContent='center'; loading.style.padding='2rem';
  const spinner = document.createElement('div'); spinner.className='spinner'; loading.appendChild(spinner); out.appendChild(loading);

  try{
    const resp = await fetch(`${apiBase}/api/products/?limit=100`);
    if (!resp.ok) throw new Error(`${resp.status} ${resp.statusText}`);
    const data = await resp.json();
    const list = Array.isArray(data) ? data : (data.results || data || []);
    out.innerHTML = '';
    if (!list || list.length===0){ out.innerHTML = '<p>Không tìm thấy sản phẩm.</p>'; return; }

    // Apply search & sort
    const q = (document.getElementById('search').value || '').toLowerCase().trim();
    const sort = document.getElementById('sort').value;
    let filtered = list.filter(p => !q || (p.name||'').toLowerCase().includes(q) || (p.description||'').toLowerCase().includes(q));
    if (sort==='price_asc') filtered.sort((a,b)=>Number(a.price||0)-Number(b.price||0));
    if (sort==='price_desc') filtered.sort((a,b)=>Number(b.price||0)-Number(a.price||0));

    for (const p of filtered){ out.appendChild(makeCard(p)); }
  }catch(err){ out.innerHTML = `<p>Lỗi khi tải: ${err.message}</p>`; }
}

document.getElementById('refresh').addEventListener('click', loadProducts);
document.getElementById('search').addEventListener('input', () => { clearTimeout(window._q); window._q = setTimeout(loadProducts, 350); });
document.getElementById('sort').addEventListener('change', loadProducts);
window.addEventListener('load', loadProducts);

// --- Cart integration ---
const DEMO_USER = 'demo@example.com';

async function addToCart(productId, quantity=1){
  try{
    const resp = await fetch(`${cartBase}/carts/${encodeURIComponent(DEMO_USER)}/items/`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({product_id:productId,quantity})});
    if (!resp.ok) throw new Error('Thêm vào giỏ thất bại');
    await fetchCart();
    showToast('Đã thêm vào giỏ');
  }catch(e){ showToast(e.message || 'Lỗi mạng'); }
}

function showToast(message, timeout=2200){
  try{
    const t = document.getElementById('toast');
    if (!t) return;
    t.firstElementChild.textContent = message || 'Thông báo';
    t.style.display = 'block';
    t.style.opacity = '1';
    clearTimeout(window._toast_timer);
    window._toast_timer = setTimeout(()=>{ t.style.transition='opacity 300ms'; t.style.opacity='0'; setTimeout(()=>{ t.style.display='none'; t.style.transition=''; },350); }, timeout);
  }catch(e){ console.warn('toast',e); }
}

async function fetchCart(){
  try{
    const resp = await fetch(`${cartBase}/carts/${encodeURIComponent(DEMO_USER)}/`);
    if (!resp.ok) throw new Error('Không lấy được giỏ hàng');
    const data = await resp.json();
    renderCart(data);
    return data;
  }catch(e){ console.error(e); document.getElementById('cart-contents').innerHTML = `<p>Lỗi: ${e.message}</p>`; }
}

function formatMoneyVND(amount){ return new Intl.NumberFormat('vi-VN',{style:'currency',currency:'VND'}).format(Number(amount||0)); }

function renderCart(summary){
  const el = document.getElementById('cart-contents'); el.innerHTML='';
  if (!summary || !summary.items || summary.items.length===0){ el.innerHTML='<p>Giỏ rỗng</p>'; document.getElementById('cart-count').textContent='0'; document.getElementById('cart-total').textContent='Tổng: 0₫'; return; }
  document.getElementById('cart-count').textContent = String(summary.item_count || summary.items.length || 0);
  for (const it of summary.items){
    const row = document.createElement('div'); row.className='cart-item';
    const thumb = document.createElement('img'); thumb.className='cart-thumb'; thumb.src = getImageForProduct({id: it.product_id, name: it.product_name});
      thumb.onerror = function(){
        const n = (it.product_name||'').toLowerCase();
        if (n.includes('phone')||n.includes('laptop')||n.includes('headphone')) this.src='/static/images/placeholder-electronics.svg';
        else if (n.includes('sneak')||n.includes('jacket')||n.includes('shirt')) this.src='/static/images/placeholder-fashion.svg';
        else this.src='/static/images/placeholder-default.svg';
      };
    const meta = document.createElement('div'); meta.className='cart-meta';
    meta.innerHTML = `<div class="name">${it.product_name}</div><div class="price">${formatMoneyVND(it.unit_price)}</div>`;
    const qtyWrap = document.createElement('div'); qtyWrap.className='qty-controls';
    const dec = document.createElement('button'); dec.className='btn'; dec.textContent='-';
    const qty = document.createElement('span'); qty.textContent = String(it.quantity); qty.style.minWidth='24px'; qty.style.textAlign='center';
    const inc = document.createElement('button'); inc.className='btn'; inc.textContent='+';
    dec.addEventListener('click', async ()=>{ const q = Math.max(1, Number(it.quantity)-1); await updateCartItem(it.id, q); });
    inc.addEventListener('click', async ()=>{ const q = Number(it.quantity)+1; await updateCartItem(it.id, q); });
    const remove = document.createElement('button'); remove.className='btn danger'; remove.textContent='Xóa'; remove.addEventListener('click', async ()=>{ if(confirm('Xóa sản phẩm khỏi giỏ?')){ await deleteCartItem(it.id); } });
    qtyWrap.appendChild(dec); qtyWrap.appendChild(qty); qtyWrap.appendChild(inc);
    const right = document.createElement('div'); right.style.display='flex'; right.style.flexDirection='column'; right.style.alignItems='flex-end';
    const subtotal = document.createElement('div'); subtotal.className='price'; subtotal.textContent = formatMoneyVND(Number(it.line_total||it.unit_price*it.quantity||0));
    right.appendChild(subtotal); right.appendChild(remove);
    row.appendChild(thumb); row.appendChild(meta); row.appendChild(qtyWrap); row.appendChild(right);
    el.appendChild(row);
  }
  document.getElementById('cart-total').textContent = 'Tổng: '+ formatMoneyVND(summary.total);
}

async function updateCartItem(itemId, quantity){
  const resp = await fetch(`${cartBase}/carts/${encodeURIComponent(DEMO_USER)}/items/${itemId}/`, {method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({quantity})});
  if (!resp.ok) return showToast('Cập nhật thất bại');
  await fetchCart();
}

async function deleteCartItem(itemId){
  const resp = await fetch(`${cartBase}/carts/${encodeURIComponent(DEMO_USER)}/items/${itemId}/`, {method:'DELETE'});
  if (!resp.ok) return showToast('Xóa thất bại');
  await fetchCart();
}

async function clearCart(){
  const resp = await fetch(`${cartBase}/carts/${encodeURIComponent(DEMO_USER)}/`, {method:'DELETE'});
  if (!resp.ok) return showToast('Xóa thất bại');
  await fetchCart();
}

async function checkout(){
  const summary = await fetchCart();
  if (!summary || !summary.items || summary.items.length===0){ return showToast('Giỏ rỗng'); }
  const contact = prompt('Tên liên hệ (ví dụ: Demo User)', 'Demo User'); if (!contact) return;
  const phone = prompt('Số điện thoại', '0123456789'); if (!phone) return;
  const address = prompt('Địa chỉ giao hàng', 'Hanoi'); if (!address) return;
  const payload = { user_id: DEMO_USER, contact_name: contact, contact_phone: phone, shipping_address: address, items: summary.items.map(i=>({product_id:i.product_id, product_name:i.product_name, quantity:i.quantity, unit_price:i.unit_price})) };
  const resp = await fetch(`${orderBase}/api/orders/checkout/`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  if (!resp.ok) return showToast('Thanh toán thất bại');
  const order = await resp.json();
  showToast('Thanh toán thành công');
  await clearCart();
}

document.getElementById('open-cart').addEventListener('click', ()=>{ const m=document.getElementById('cart-modal'); m.style.display = m.style.display==='none' ? 'block' : 'none'; fetchCart(); });
document.getElementById('clear-cart').addEventListener('click', ()=>{ if(confirm('Xóa toàn bộ giỏ?')) clearCart(); });
document.getElementById('checkout').addEventListener('click', checkout);
document.getElementById('cta').addEventListener('click', ()=>{ document.getElementById('open-cart').click(); });

// --- Orders (view) ---
async function fetchOrders(){
  try{
    const resp = await fetch(`${orderBase}/api/orders/?user_id=${encodeURIComponent(DEMO_USER)}`);
    if (!resp.ok) throw new Error('Không lấy được đơn hàng');
    const data = await resp.json();
    renderOrders(data);
  }catch(e){ console.error(e); document.getElementById('orders-list').innerHTML = `<p>Lỗi: ${e.message}</p>`; }
}

function renderOrders(list){
  const el = document.getElementById('orders-list'); el.innerHTML='';
  if (!list || list.length===0){ el.innerHTML='<p>Không có đơn hàng.</p>'; return; }
  for (const o of list){
    const box = document.createElement('div'); box.className='order-box';
    const top = document.createElement('div'); top.className='order-meta';
    const h = document.createElement('div'); h.style.fontWeight='700'; h.textContent = `#${o.id.substring(0,8)} — ${o.status}`;
    const info = document.createElement('div'); info.style.color='rgba(230,238,246,0.6)'; info.textContent = `${o.items?o.items.length:0} items — ${formatMoneyVND(o.total_amount||o.total||0)}`;
    top.appendChild(h); top.appendChild(info);
    box.appendChild(top);
    // show first 3 item thumbnails
    const thumbs = document.createElement('div'); thumbs.style.display='flex'; thumbs.style.gap='8px'; thumbs.style.marginTop='8px';
    for (let i=0;i<Math.min(3,(o.items||[]).length);i++){
      const it = o.items[i]; const t = document.createElement('img'); t.src = getImageForProduct({id: it.product_id, name: it.product_name}); t.style.width='64px'; t.style.height='64px'; t.style.objectFit='cover'; t.style.borderRadius='6px'; thumbs.appendChild(t);
        t.onerror = function(){
          const n = (it.product_name||'').toLowerCase();
          if (n.includes('phone')||n.includes('laptop')||n.includes('headphone')) this.src='/static/images/placeholder-electronics.svg';
          else if (n.includes('sneak')||n.includes('jacket')||n.includes('shirt')) this.src='/static/images/placeholder-fashion.svg';
          else this.src='/static/images/placeholder-default.svg';
        };
    }
    box.appendChild(thumbs);
    el.appendChild(box);
  }
}

document.getElementById('open-orders').addEventListener('click', ()=>{ const m=document.getElementById('orders-modal'); m.style.display = m.style.display==='none' ? 'block' : 'none'; fetchOrders(); });
document.getElementById('close-cart').addEventListener('click', ()=>{ document.getElementById('cart-modal').style.display='none'; });
document.getElementById('close-orders').addEventListener('click', ()=>{ document.getElementById('orders-modal').style.display='none'; });
