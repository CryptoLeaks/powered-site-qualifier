// Offline official Future AGI local metric. No keys, cloud telemetry or provider calls.
import {LocalEvaluator} from '@future-agi/agent-learning-kit/local';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
const py=fileURLToPath(new URL('./evidence_report.py',import.meta.url));
const dataset=JSON.parse(execFileSync(process.env.PYTHON||'python3',[py],{encoding:'utf8'}));
const evaluator=new LocalEvaluator();
const check=(actual,expected)=>{
 const result=evaluator.evaluate('contains',[{response:`classification=${actual};`}],{keyword:`classification=${expected};`});
 const row=result.results.eval_results[0];
 if(!row)throw Error('No sponsor metric result');
 return row.output;
};
const rows=dataset.rows.map(r=>({id:r.id,expected:r.expected,baseline:r.baseline,current:r.current,baseline_metric:check(r.baseline,r.expected),current_metric:check(r.current,r.expected)}));
const passes=label=>rows.reduce((total,r)=>total+Number(r[label]===1||r[label]===true),0);
const result={sdk:'@future-agi/agent-learning-kit@0.4.1',metric:'LocalEvaluator.contains',synthetic:true,as_of:dataset.as_of,baseline_commit:dataset.baseline_commit,before_passes:passes('baseline_metric'),after_passes:passes('current_metric'),total:rows.length,rows};
console.log(JSON.stringify(result,null,2));
if(result.after_passes!==rows.length)process.exitCode=1;
