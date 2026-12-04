'use strict';
const out=document.getElementById('result');
document.getElementById('check').addEventListener('click',async()=>{
  out.textContent='Inspecting the local fixture…';
  try{
    const payload={mode:document.getElementById('mode').value,
      coordinate:document.getElementById('coordinate').value,
      profile:document.getElementById('profile').value};
    const res=await fetch('/inspect',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),cache:'no-store'});
    out.textContent=JSON.stringify(await res.json(),null,2);
  }catch{out.textContent='Local preview unavailable (no fallback or network retry).'}
});
