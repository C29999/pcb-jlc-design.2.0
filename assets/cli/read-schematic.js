// Read-only canvas snapshot. Activate a schematic page before running with
// --expect-project and --expect-document. Empty netlists are failures.
const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (current?.documentType !== 1) throw new Error('Activate the intended schematic page first');
const consistent = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 20000});
if (!consistent.ok) return {ok: false, stage: 'consistency', consistent};
const text = await eda.sch_Netlist.getNetlist('JLCEDA');
if (!text?.trim()) throw new Error('No native netlist was returned');
const netlist = JSON.parse(text);
if (!netlist.components || !Object.keys(netlist.components).length) throw new Error('Native netlist contains no components');
const rules = await eda.sch_Drc.check(true, false, true);
if (!Array.isArray(rules)) throw new Error('DRC did not return its complete detail array');
return {ok: true, document: current, consistent, netlist, rules,
        scope: 'Readback completed; ok does not mean the design passed DRC, electrical review or persistence checks.'};
