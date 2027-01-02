"""A reader of the look file that shares no code with the writer: it rebuilds the look from the dictionary alone, as an engine would, so that
the tests can hold a rebuild against the render it came from. Used by test_cel.py."""
import bpy


def lin(h): return [x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in (int(h[i:i+2],16)/255 for i in (1,3,5))]
def build(mat,e,L,stored_normal=False):
    old_tex=next((n.image for n in mat.node_tree.nodes if n.type=='TEX_IMAGE'),None)
    nt=mat.node_tree; nt.nodes.clear(); N=nt.nodes.new
    def math_(op,a,b=0.0):
        n=N('ShaderNodeMath'); n.operation=op
        for i,v in enumerate((a,b)):
            if isinstance(v,bpy.types.NodeSocket): nt.links.new(v,n.inputs[i])
            else: n.inputs[i].default_value=v
        return n.outputs[0]
    def vec(op,a,b=None):
        n=N('ShaderNodeVectorMath'); n.operation=op
        for i,v in enumerate((a,b)):
            if v is None: continue
            if isinstance(v,bpy.types.NodeSocket): nt.links.new(v,n.inputs[i])
            else: n.inputs[i].default_value=v
        return n.outputs['Value' if op=='DOT_PRODUCT' else 'Vector']
    def hermite(u): return math_('MULTIPLY',math_('MULTIPLY',u,u),math_('SUBTRACT',3.0,math_('MULTIPLY',2.0,u)))
    def clamp01(x): return math_('MINIMUM',math_('MAXIMUM',x,0.0),1.0)
    def S(x,edge,soft): return hermite(clamp01(math_('DIVIDE',math_('SUBTRACT',x,edge-soft/2),soft)))
    def mix(a,b,f):                                           # a + (b-a) f, in linear light
        a=a if isinstance(a,bpy.types.NodeSocket) else tuple(a); b=b if isinstance(b,bpy.types.NodeSocket) else tuple(b)
        return vec('ADD',a,vec('MULTIPLY',vec('SUBTRACT',b,a),comb(f)))
    def comb(f):
        n=N('ShaderNodeCombineXYZ')
        for i in range(3):
            if isinstance(f,bpy.types.NodeSocket): nt.links.new(f,n.inputs[i])
            else: n.inputs[i].default_value=f
        return n.outputs[0]
    g=N('ShaderNodeNewGeometry'); n_=g.outputs['Normal']; v=g.outputs['Incoming']          # Blender turns the normal on back faces, as the contract asks
    if stored_normal: n_=vec('MULTIPLY',n_,comb(math_('SUBTRACT',1.0,math_('MULTIPLY',2.0,g.outputs['Backfacing']))))      # turned back: the normal as the file stores it
    if e['kind']=='ink':
        col=comb(0.0); c_=lin(e['colour']); n=N('ShaderNodeCombineXYZ'); [setattr(n.inputs[i],'default_value',c_[i]) for i in range(3)]; col=n.outputs[0]
    else:
        t=L['lights'][e['light']]['towards']; light=(t[0],-t[2],t[1])                      # glTF axes back to Blender's
        lit=vec('DOT_PRODUCT',n_,light)
        if e['base_picture']:
            tx=N('ShaderNodeTexImage'); tx.image=old_tex; base=tx.outputs[0]; shadow=vec('MULTIPLY',base,tuple(e['shade_multiply']))
        else: base=lin(e['base']); shadow=lin(e['shadow'])
        tone=S(lit,e['at'],e['soft'])
        if 'cast' in e: tone=math_('MINIMUM',tone,S(lit,e['cast']['at'],e['cast']['soft']))
        col=mix(shadow,base,tone)
        if 'lift' in e:
            u=e['lift']; col=mix(col,lin(u['colour']),math_('MULTIPLY',S(vec('DOT_PRODUCT',n_,v),u['edge'],u['soft']),math_('SUBTRACT',1.0,tone)))
        if 'deep' in e: col=mix(lin(e['deep']['colour']),col,S(lit,e['deep']['at'],e['deep']['soft']))
        if 'fade' in e:
            z=N('ShaderNodeSeparateXYZ'); nt.links.new(g.outputs['Position'],z.inputs[0]); f=e['fade']
            col=mix(col,lin(f['colour']),hermite(clamp01(math_('DIVIDE',math_('SUBTRACT',z.outputs[2],f['from']),f['to']-f['from']))))
        if 'highlight' in e:
            h=e['highlight']; half=vec('NORMALIZE',vec('ADD',light,v))
            col=mix(col,lin(h['colour']),math_('MULTIPLY',h['strength'],S(vec('DOT_PRODUCT',n_,half),h['edge'],h['soft'])))
        if 'rim' in e:
            r=e['rim']; w=S(math_('SUBTRACT',1.0,vec('DOT_PRODUCT',n_,v)),r['edge'],r['soft'])
            col=mix(col,lin(r['colour']),math_('MULTIPLY',math_('MULTIPLY',r['strength'],w),S(lit,0.0,0.2)))
    em=N('ShaderNodeEmission'); out=N('ShaderNodeOutputMaterial'); nt.links.new(col,em.inputs[0])
    if e['kind']=='ink':
        tr=N('ShaderNodeBsdfTransparent'); ms=N('ShaderNodeMixShader'); nt.links.new(g.outputs['Backfacing'],ms.inputs[0]); nt.links.new(em.outputs[0],ms.inputs[1]); nt.links.new(tr.outputs[0],ms.inputs[2]); nt.links.new(ms.outputs[0],out.inputs[0])
        mat.use_backface_culling=True
    else: nt.links.new(em.outputs[0],out.inputs[0])

def apply(L, stored_normal=False):
    """Give every toon and ink material of the scene the shader that the look file describes."""
    for e in L['materials']:
        if e['kind'] in ('toon', 'ink'): build(bpy.data.materials[e['name']], e, L, stored_normal)
