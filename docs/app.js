const $=id=>document.getElementById(id), panel=$('panel')
const money=n=>n.toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:2})
const seed=[
 ['2023 Mazda CX-5','SUV',18800,'#bd3640'],
 ['2022 Toyota Camry','Sedan',15600,'#527aa2','Brake pads',0],
 ['2024 Volvo XC60','SUV',28400,'#adb8bf'],
 ['2021 Honda Civic','Sedan',12800,'#16645d',null,null,16000],
 ['2023 Ford Escape','SUV',17300,'#bd8431','Headlamp',1],
 ['2022 Lexus ES','Sedan',21800,'#394758']
]
const fresh=()=>seed.map(([name,type,cost,color,part,stage,sale])=>({name,type,cost,color,part,stage,sale}))
let cars=fresh()
const status=c=>c.sale?'Sold':c.part&&c.stage<2?'In service':'Available'
const price=c=>c.sale||Math.round(c.cost*125)/100
const safe=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
function art(c){
 const suv=c.type==='SUV'
 return `<svg aria-hidden="true" viewBox="0 0 200 80"><ellipse cx="100" cy="68" rx="95" ry="6" fill="#10232d20"/>
 <path fill="${c.color}" d="M6 55L10 35 ${suv?'17 12 Q60 5 114 12':'35 33 60 17 Q87 12 119 18'} L150 36 Q193 39 194 51L193 61H8Z"/>
 <path fill="#183346" d="${suv?'M23 16H75V34H18Z M80 16H112L140 34H80Z':'M44 34L64 20H89V34Z M94 20H116L141 34H94Z'}"/>
 <path stroke="white" opacity=".55" stroke-width="2" d="M14 40L170 40M75 44h10m28 0h10"/>
 <path fill="#ffefba" d="M174 43l14 3 3 6h-12Z"/><path stroke="#132a38" stroke-width="4" d="M9 60H191"/>
 ${[42,157].map(x=>`<circle cx="${x}" cy="58" r="15" fill="#152632"/><circle cx="${x}" cy="58" r="9" fill="#c7d1d6"/><circle cx="${x}" cy="58" r="4" fill="#64737a"/>`).join('')}</svg>`
}
// These fictional accounts only change the interface. No credentials leave the page.
const accounts = { staff: 'staff123', manager: 'manager123' }
let role = 'customer'
function switchRole(next) {
 role = next
 $('guide').open = false
 commit()
 window.scrollTo(0,0)
}
function login(name='') {
 show(`<h2>Demo login</h2><form id="signin" autocomplete="off">
 <label>Username<input required id="username" autocapitalize="none"></label>
 <label>Password<input required id="password" type="password" autocomplete="off"></label>
 <small>Use only the demo logins shown below.</small>
 <p id="loginError" role="alert"></p><button class="gold">Sign in</button>
 </form><p>Staff: staff / ${accounts.staff}<br>Manager: manager / ${accounts.manager}</p>`)
 $('username').value=name
 $('password').value=accounts[name]||''
 $('signin').onsubmit=e=>{
  e.preventDefault()
  const user=$('username').value.trim().toLowerCase()
  if(Object.hasOwn(accounts,user)&&accounts[user]===$('password').value) switchRole(user)
  else $('loginError').textContent='Check the demo username and password.'
 }
}
for(const [name,pass] of Object.entries(accounts)){
 $(name).innerHTML=`<p>Username <code>${name}</code></p><p>Password <code>${pass}</code></p><button>Fill ${name} login</button>`
 $(name).querySelector('button').onclick=()=>login(name)
}
$('browse').onclick=()=>switchRole('customer')
if(window.innerWidth<=1000){
 $('guide').open=false
 const layout=document.querySelector('.layout')
 layout.prepend(document.querySelector('aside'))
}
function render(){
 const guest=role==='customer', manager=role==='manager'
 $('role').textContent=role[0].toUpperCase()+role.slice(1)
 $('auth').textContent=guest?'Staff login':'Sign out'
 $('auth').onclick=()=>guest?login():switchRole('customer')
 $('title').textContent=guest?'Available vehicles':manager?'Manager dashboard':'Staff inventory'
 $('filter').hidden=guest
 $('stats').hidden=$('report').hidden=$('add').hidden=!manager
 $('reset').hidden=guest
 $('hint').textContent=guest?'Select a vehicle to see its details.':'Select a vehicle to manage parts or record a sale.'

 const sold=cars.filter(c=>c.sale)
 const revenue=sold.reduce((n,c)=>n+c.sale,0)
 $('stats').innerHTML=['Available','In service','Sold','Sales revenue'].map((s,i)=>`<div><small>${s}</small><b>${i===3?money(revenue):cars.filter(c=>status(c)===s).length}</b></div>`).join('')
 $('list').innerHTML=cars.map((c,i)=>{
 if(guest&&status(c)!=='Available')return ''
 if(!$('filter').selectedIndex||$('filter').value===status(c)){
 if(c.name.toLowerCase().includes($('query').value.trim().toLowerCase()))
 return `<button class="row" data-id="${i}">${art(c)}<span>${safe(c.name)}<small>${c.type} · Stock #${1000+cars.length-i}</small></span><em class="${c.sale?'sold':status(c)==='Available'?'':'service'}">${status(c)}</em><span class="price">${money(price(c))}</span></button>`
 }
 }).join('')||'<p class="empty">No matches. Try another search or status.</p>'
 $('report').onclick=manager?()=>show(`<h2>Sales report</h2>${sold.map(c=>`<p>${safe(c.name)} · ${money(c.sale)}</p>`).join('')}<hr>Revenue<b>${money(revenue)}</b>Revenue less purchase costs<b>${money(revenue-sold.reduce((n,c)=>n+c.cost,0))}</b><small>Excludes parts and other expenses.</small>`):null
}
function show(html){
 panel.innerHTML=html+'<button id="close">Close</button>'
 $('close').onclick=()=>panel.close()
 panel.showModal()
}
function commit(){panel.close();$('query').value='';$('filter').selectedIndex=0;render()}
function details(c){
 if(role==='customer'){
  if(status(c)==='Available')show(`${art(c)}<h2>${safe(c.name)}</h2><p>${c.type} · Available</p><b>${money(price(c))}</b><p>Stock #${1000+cars.length-cars.indexOf(c)}</p>`)
  return
 }
 const working=status(c)==='In service'
 show(`${art(c)}<h2>${safe(c.name)}</h2>${status(c)} · ${money(price(c))}${role==='manager'?`<p>Purchase cost · ${money(c.cost)}</p>`:''}
 ${c.part?`<p>${c.part} · ${['Ordered','Received','Installed'][c.stage]}</p>`:''}
 ${c.sale?'':working?`<button class="gold" id="advance">Mark ${c.stage?'installed':'received'}</button>`:
 `<button class="gold" id="sell">Record sale for ${money(price(c))}</button>
 <select id="part" aria-label="Choose part"><option>Brake pads</option><option>Headlamp</option><option>Oil filter</option></select><button id="order">Order part</button>`}`)
 if(c.sale)return
 const refresh=()=>{panel.close();render();details(c)}
 if(working)$('advance').onclick=()=>{c.stage++;refresh()}
 else{
 $('sell').onclick=()=>{c.sale=price(c);commit()}
 $('order').onclick=()=>{c.part=$('part').value;c.stage=0;refresh()}
 }
}
$('list').onclick=e=>{const row=e.target.closest('button');if(row)details(cars[row.dataset.id])}
$('query').oninput=$('filter').onchange=render
$('reset').onclick=()=>{cars=fresh();commit()}
$('add').onclick=()=>{
 if(role!=='manager')return
 show(`<h2>Add vehicle</h2><form id="entry"><label>Year, make and model<input name="model" placeholder="2024 Honda Accord" maxlength="42" required pattern=".*\\S.*"></label><label>Body type<select name="body"><option>Sedan</option><option>SUV</option></select></label><label>Purchase cost ($)<input type="number" min="1" max="999999" required name="cost"></label><p>List price includes a 25% markup.</p><button class="gold">Add to inventory</button></form>`)
 $('entry').onsubmit=e=>{
 e.preventDefault()
 const data=new FormData(e.target)
 cars.unshift({name:data.get('model').trim(),type:data.get('body'),cost:Number(data.get('cost')),color:'#286786'})
 commit()
 }
}
render()
