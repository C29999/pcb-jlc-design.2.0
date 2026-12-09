const __pcbTarget = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!__pcbTarget || __pcbTarget.parentProjectUuid !== "2e672d36159c47e49aebd9a875062e8f") throw new Error('PCB_CLI_PROJECT_MISMATCH: activate the intended project document first');
if (__pcbTarget.uuid !== "d02d297df587089c") throw new Error('PCB_CLI_DOCUMENT_MISMATCH: active document changed');
return await (async (__CLI__) => {
if ((await eda.sch_PrimitiveComponent.getAll()).some(c=>c.getState_Designator()==='R1')) {
  throw new Error('R1 already exists; inspect state instead of repeating this write');
}
const device = await eda.lib_Device.get('b948db94476e4027ac8953235755ec96');
if (device.property.supplierId !== 'C25804' || device.property.manufacturerId !== '0603WAF1002T5E') {
  throw new Error('Library identity changed');
}
const symbol = await eda.lib_Symbol.getGeometry(device.association.symbolUuid, device.libraryUuid);
const footprint = await eda.lib_Footprint.getGeometry(device.association.footprintUuid, device.libraryUuid);
if (symbol?.pins.length !== 2 || footprint?.pads.length !== 2) throw new Error('Unexpected library geometry');
const component = await eda.sch_PrimitiveComponent.create(device, 500, 500, undefined, 0, false, true, true);
const editable = component.toAsync();
editable.setState_Designator('R1');
await editable.done();
const primitiveId = component.getState_PrimitiveId();
return {ok:true, primitiveId, device, symbol, footprint,
        pins: await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(primitiveId)};

})({args: JSON.parse("{}")});
