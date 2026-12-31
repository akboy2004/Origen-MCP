// The visual preview, glTF and V64 request all come from one layout.
// Sizes and centres are specified in millimetres. glTF uses metres and Y up.
(() => {
  const finishes = {
    graphite: [0.055, 0.064, 0.08], steel: [0.42, 0.47, 0.56],
    orange: [1, 0.123, 0.008], ice: [0.04, 0.59, 1], mint: [0.03, 0.84, 0.55]
  };
  const accents = ['orange', 'ice', 'mint'];
  function plan(spec) {
    if (!spec || Object.keys(spec).length !== 2 || !Number.isInteger(spec.gates)
      || spec.gates < 1 || spec.gates > 5 || !accents.includes(spec.accent)) {
      throw Error('Choose 1 to 5 gates and an orange, ice or mint light.');
    }
    const {gates, accent} = spec;
    const parts = [];
    function box(name, center, size, material) {
      parts.push({name, center, size, material});
    }
    const length = (gates - 1) * 1800 + 2000;
    box('Deck', [0, 90, 0], [4700, 180, length], 'graphite');
    for (const side of [-1, 1]) {
      box(side < 0 ? 'Left_track' : 'Right_track', [side * 1170, 185, 0], [60, 10, length], accent);
    }
    for (let i = 0; i < gates; i++) {
      const id = 'Gate_' + (i + 1);
      const z = (i * 2 + 1 - gates) * 900;
      for (const side of [-1, 1]) {
        const n = id + (side < 0 ? '_L' : '_R');
        box(n + '_foot', [side * 1800, 360, z], [620, 360, 740], 'steel');
        box(n + '_post', [side * 1800, 1830, z], [360, 2580, 440], 'graphite');
        box(n + '_strip', [side * 1650, 1830, z + 230], [60, 2580, 20], accent);
      }
      box(id + '_beam', [0, 3280, z], [3960, 320, 440], 'steel');
      box(id + '_light', [0, 3150, z + 230], [3360, 60, 20], accent);
    }
    return parts;
  }

  function gltf(spec) {
    const parts = plan(spec);
    const colors = ['graphite', 'steel', spec.accent];
    const vertices = [], normals = [];
    // Six flat-shaded faces. Place the face normal on each axis in turn.
    for (let axis = 0; axis < 3; axis++) for (const side of [-1,1]) {
      for (const [u,v] of [[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]]) {
        const xyz = [0,0,0], normal = [0,0,0];
        normal[axis] = side;
        xyz[axis] = side / 2;
        xyz[(axis+1)%3] = u * side / 2;
        xyz[(axis+2)%3] = v / 2;
        vertices.push(...xyz);
        normals.push(...normal);
      }
    }
    const buf = new DataView(new ArrayBuffer(864));
    [...vertices, ...normals].forEach((n,i) => buf.setFloat32(i*4,n,true));
    const encoded = btoa(String.fromCharCode(...new Uint8Array(buf.buffer)));
    return {
      asset: {version:'2.0',generator:'Origen MCP V64 / Transit'},
      scene: 0, scenes: [{name:'Transit',nodes:parts.map((_,i)=>i)}],
      nodes: parts.map(p=>({name:p.name, mesh:colors.indexOf(p.material),
        translation:p.center.map(n=>n/1000), scale:p.size.map(n=>n/1000)})),
      materials: colors.map((name,i)=>({name, pbrMetallicRoughness:{
        baseColorFactor:[...finishes[name],1], metallicFactor:[.68,.74,0][i], roughnessFactor:.33},
        emissiveFactor:i===2?finishes[name]:[0,0,0]})),
      meshes: colors.map((name,material)=>({name,primitives:[{attributes:{POSITION:0,NORMAL:1},material}]})),
      accessors: [{bufferView:0,componentType:5126,count:36,type:'VEC3',min:[-.5,-.5,-.5],max:[.5,.5,.5]},
        {bufferView:1,componentType:5126,count:36,type:'VEC3'}],
      bufferViews: [0,432].map(byteOffset=>({buffer:0,byteOffset,byteLength:432,target:34962})),
      buffers: [{byteLength:864,uri:'data:application/octet-stream;base64,'+encoded}]
    };
  }
  // Convert the glTF Y-up template to Blender Z-up. V64 accepts integer
  // percentages of one metre. Repeated arches use native array steps.
  function request(spec) {
    const rgb={graphite:'424754',steel:'acb6c5',orange:'ff6000',ice:'24c4ff',mint:'2cf6ae'};
    const steps=plan(spec).slice(0,11).map((p,i)=>{
      const [x,y,z]=p.center, [w,h,d]=p.size;
      const item={op:'box',id:p.name,position_mm:[x,-z || 0,y],scale_percent:[w/10,d/10,h/10],rgb:rgb[p.material]};
      if(i>=3 && spec.gates>1) Object.assign(item,{copies:spec.gates,step_mm:[0,-1800,0]});
      return item;
    });
    steps.push({op:'inspect',id:'Deck'});
    return {engine:'blender',steps};
  }
  globalThis.OrigenScene = {plan, gltf, accents, request};
})();
