const __pcbTarget = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!__pcbTarget || __pcbTarget.parentProjectUuid !== "2e672d36159c47e49aebd9a875062e8f") throw new Error('PCB_CLI_PROJECT_MISMATCH: activate the intended project document first');
if (__pcbTarget.uuid !== "d02d297df587089c") throw new Error('PCB_CLI_DOCUMENT_MISMATCH: active document changed');
return await (async (__CLI__) => {
// Read-only canvas snapshot. Activate a schematic page before running with
// --expect-project and --expect-document. Empty netlists are failures.
const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (current?.documentType !== 1) throw new Error('Activate the intended schematic page first');
const consistent = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 20000});
if (!consistent.ok) return {ok: false, stage: 'consistency', consistent};
const text = await eda.sch_Netlist.getNetlist('JLCEDA');
if (!text?.trim()) throw new Error('No native netlist was returned');
const netlist = JSON.parse(text);
const rules = await eda.sch_Drc.check(true, false, true);
if (!Array.isArray(rules)) throw new Error('DRC did not return its complete detail array');
return {ok: true, document: current, consistent, netlist, rules,
        scope: 'Readback completed; ok does not mean the design passed DRC, electrical review or persistence checks.'};

})({args: JSON.parse("{}"), target: null});
