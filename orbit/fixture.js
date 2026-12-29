// Live inputs, desktop screenshots, file paths and identities never enter the sample.
import {parse,create,advance} from './ledger.js';
const seed=[
  ['RC-12','Sable','Beacon','index','EV-12','2026-03-12T16:10:00Z'],
  ['RC-20','Rill','Tidepool','plan','EV-20','2026-04-16T09:00:00Z'],
  ['RC-21','Iris','Beacon','check','EV-21','2026-04-16T09:30:00Z'],
  ['RC-22','Iris','Tidepool','link','EV-22','2026-04-16T10:15:00Z'],
  ['RC-23','Rill','Meadow','review','EV-23','2026-04-16T10:50:00Z']
];
const later=[
  ...seed.slice(0,4),
  ['RC-23','Rill','Meadow','recheck','EV-23b','2026-04-16T11:35:00Z'],
  ['RC-24','Iris','Meadow','close','EV-24','2026-04-16T11:50:00Z']
];
export function sample(copy) {
  const decode=list=>parse(JSON.stringify(list.map(([memory_id,author,project,step,reference,observed_at])=>({
    memory_id, author, project, technical_steps:[copy('step_'+step)],evidence:[reference],observed_at
  }))), 'json');
  const state=create(decode(seed),['Sable']);
  state.current.opened='2026-04-16T11:00:00.000Z';
  const result=advance(state,decode(later));
  result.current.opened='2026-04-16T12:00:00.000Z';
  return result;
}
