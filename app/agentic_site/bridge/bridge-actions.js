// ONLY public fictional cases are shared with callers. No private input, browsing
// state, session data, arbitrary calls, writes, payments or keys cross this bridge.
import {exampleAction,demoAction} from "../qualification.js";
export function registerActions(actions){
  for(const action of [exampleAction(),demoAction()]){
    actions.register({...action,availability:"bridge",callerOrigins:["*"]});
  }
}
