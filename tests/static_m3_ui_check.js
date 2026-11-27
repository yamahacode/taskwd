/* Node-side markup/contract check; not a substitute for browser UAT. */
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const context=vm.createContext({
 S:{data:{forms:[{id:4,name:'Maintenance request',status:'published',version:2,
   fields:[{id:'severity',label:'Severity',type:'select'},{id:'detail',label:'Details',type:'text'}]}],
   members:[{id:1,name:'Owner',role:'owner'},{id:2,name:'Engineer',role:'member'}],
   processDefinitions:[],processInstances:[]}},
 esc:x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;'),
 ico:()=>'<svg></svg>',titleRow:()=>'',primary:()=>'',allowedAdmin:()=>true,allowedEdit:()=>true
});
vm.runInContext(fs.readFileSync('static/process_ui.js','utf8'),context);
vm.runInContext(fs.readFileSync('static/process_builder_ui.js','utf8'),context);
const markup=vm.runInContext(`m3Editor={steps:[{key:'request',title:'Submit request',type:'form',form_id:4,form_version:2,
    field_map:{severity:'severity'},routes:[{field:'severity',equals:'high',to:'approve'}]},
    {key:'approve',title:'Manager approve',type:'approval'}]};
    m3Editor.steps.map((s,i)=>m3StepCard(s,i)).join('');`,context);
for(const fragment of ['data-m3-action="up"','data-m3-action="down"','data-m3-action="remove"',
   'data-m3-prop="form_id"','Form → process data','data-m3-r="equals"','data-m3-map="severity"',
   'Move step up','Manager approve'])assert(markup.includes(fragment),`Missing ${fragment}`);
assert(!markup.includes('key | title | type | optional JSON'));
assert(fs.readFileSync('static/index.html','utf8').includes('/process_builder_ui.js'));
assert(fs.readFileSync('static/service-worker.js','utf8').includes('/process_builder_ui.js'));
console.log('PASS: M3 Process Studio markup and asset integration');
