const menu=document.querySelector('#menu'), nav=document.querySelector('nav'), create=document.querySelector('.create button'), choices=document.querySelector('#choices');
function toggle(target){
  for(const btn of [menu,create]){
    const open=btn===target && btn.getAttribute('aria-expanded')!=='true';
    btn.setAttribute('aria-expanded',String(open));
    if(btn===menu)nav.classList.toggle('open',open);
    else choices.hidden=!open;
  }
}
document.addEventListener('click',e=>toggle(e.target.closest('button')));
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){document.querySelector('header [aria-expanded=true]')?.focus();toggle(null)}
});
const people=document.querySelector('#people');
people?.addEventListener('input',()=>{
 for(const row of document.querySelectorAll('tbody tr'))row.hidden=!row.textContent.toLowerCase().includes(people.value.trim().toLowerCase());
});
for(const label of document.querySelectorAll('.formgrid > label')){
 const input=label.nextElementSibling;
 if(input && input.id===label.htmlFor){
   const box=document.createElement('div');label.before(box);box.append(label,input)
 }
}
for(const table of document.querySelectorAll('table')){
 const headers=Array.from(table.querySelectorAll('th'),th=>th.textContent);
 for(const row of table.querySelectorAll('tbody tr'))Array.from(row.cells).forEach((td,i)=>td.dataset.label=headers[i]);
 table.classList.add('stack')
}
