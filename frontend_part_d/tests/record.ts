import {test as base,expect} from '@playwright/test';
import {mkdirSync,writeFileSync} from 'node:fs';
import path from 'node:path';
export {expect};
export const test=base.extend<{capture:void}>({
 capture:[async({page},use,testInfo)=>{
   const calls:Record<string,unknown>[]=[];
   const pending:Promise<void>[]=[];
   page.on('response',response=>{
      const request=response.request(),url=new URL(response.url());
      if(!['fetch','xhr'].includes(request.resourceType()))return;
      const row:Record<string,unknown>={method:request.method(),route:url.pathname+url.search,status:response.status(),body:request.postDataJSON()};
      calls.push(row);
      pending.push((async()=>{
         try{
           const b=await response.json();
           if(Array.isArray(b))row.records=b.length;
           else if(b.next_offset!==undefined){row.records=b.items.length;row.first=b.items[0]?.recipe_id;row.next_offset=b.next_offset}
           else if(b.recipe){row.recipe_id=b.recipe.recipe_id;row.pantry=b.pantry}
           else if('nutrition_totals' in b){row.servings=b.requested_servings;row.calories=b.nutrition_totals.calories;row.recipe_cost_usd=b.estimated_recipe_cost_usd}
           else if('cost_complete' in b){row.known_lines=b.items.length;row.unresolved=b.unresolved.length;row.subtotal=b.priced_subtotal_usd;row.full_total=b.total_cost_usd}
           else if('detail' in b)row.detail=b.detail;
         }catch{/* Navigation may have cancelled the request. */}
      })());
   });
   await use();
   await Promise.allSettled(pending);
   const dir=path.resolve('../docs/integration/browser');
   mkdirSync(dir,{recursive:true});
   writeFileSync(path.join(dir,'flow-'+testInfo.line+'.json'),JSON.stringify({scenario:testInfo.title,observed:testInfo.status,completed_at:new Date().toISOString(),calls},null,2));
 },{auto:true}]
});
