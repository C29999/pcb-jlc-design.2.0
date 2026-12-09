const target = __CLI__.target;
const pins = await eda.sch_SourcePin.getGeometry({...target,primitiveId:__CLI__.args.primitiveId});
return {ok:pins.ok,target,pins};
