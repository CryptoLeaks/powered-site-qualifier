import {exampleAction,demoAction,customAction} from "./qualification.js";
export function registerActions(actions){for(const action of [exampleAction(),demoAction(),customAction()])actions.register(action);}
