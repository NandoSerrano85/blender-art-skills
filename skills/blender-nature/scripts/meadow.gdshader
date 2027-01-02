// The paint of a drawn meadow in Godot 4: one step on the sun between two tints, cast shadows joined to the shade, normals from the masses.
// The recipe, for any engine: references/engine-shader.md. meadow.gd gives every surface of an exported meadow its settings.
shader_type spatial;
render_mode ambient_light_disabled, specular_disabled, cull_disabled, fog_disabled;

uniform int kind = 0;                 // 0 painted (turf, bark, moss), 1 rock, 2 leaf, 3 grass
uniform bool textured = false;        // the paint is in the picture (TEXCOORD_0), else in the vertex colour
uniform bool grass = false;           // tufts placed by a MultiMesh: INSTANCE_CUSTOM is (dry + rank, x, y, z)
uniform sampler2D paint : source_color, filter_linear_mipmap;
uniform bool card = false;            // leaf cards: the paint is the vertex colour times the picture, whose alpha cuts the leaves out
uniform float edge_fade = 0.0;        // leaf cards of a far tree: a card seen edge on fades, so that no long spike stands out
uniform vec3 sun_tint : source_color = vec3(1.0, 0.953, 0.863);
uniform vec3 shade_tint : source_color = vec3(0.541, 0.596, 0.733);
uniform vec3 highlight : source_color = vec3(0.706, 0.851, 0.353);      // leaf: where the sun is full on; grass: the tip of a dry tuft
uniform vec2 step_ = vec2(0.05, 0.075);
uniform vec2 rock_full = vec2(0.075, 1.41);
uniform vec2 grass_far = vec2(30.0, 40.0);      // metres: tufts thin out from the first, and are gone at the second
uniform vec3 far_ground = vec3(1.0);            // turf: where the tufts are gone, the ground they stood on (COLOR.a) is this much darker
uniform vec3 grass_low = vec3(0.25, 0.1, 0.5);  // blades shade each other under a low sun: this share of the light at a sun height of y, all of it from z

varying vec3 colour;
varying float opened;
varying float dry;
varying float gone;             // turf: how far the grass on it has thinned away

void vertex() {
	dry = 0.0;
	gone = smoothstep(grass_far.x, grass_far.y, distance((MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz, CAMERA_POSITION_WORLD)) * COLOR.a;
	if (grass) {
		dry = floor(INSTANCE_CUSTOM.x);
		// the tuft's place in the world: its place in the meadow, moved, turned and scaled as the meadow is
		float d = distance((MODEL_MATRIX * vec4(INSTANCE_CUSTOM.yzw, 1.0)).xyz, CAMERA_POSITION_WORLD);
		if (fract(INSTANCE_CUSTOM.x) < smoothstep(grass_far.x, grass_far.y, d)) { VERTEX = vec3(0.0); }      // an even thinning: every tuft has its own rank
	}
}

void fragment() {
	colour = textured ? texture(paint, UV).rgb : COLOR.rgb;
	ALPHA = 1.0;
	ALPHA_SCISSOR_THRESHOLD = 0.5;      // cut out, not blended: the leaves write depth and throw cut shadows
	if (card) {
		vec4 leaves = texture(paint, UV);
		colour = COLOR.rgb * leaves.rgb;
		vec2 step_uv = max(abs(dFdx(UV)), abs(dFdy(UV))) * vec2(textureSize(paint, 0));
		ALPHA = leaves.a * (1.0 + 0.25 * max(0.0, log2(max(step_uv.x, step_uv.y))));      // small mipmaps lose alpha, and a far crown would go thin
		if (edge_fade > 0.0 && !IN_SHADOW_PASS) {
			vec3 flat_ = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
			ALPHA *= mix(1.0, smoothstep(0.08, 0.3, abs(dot(flat_, normalize(VERTEX)))), edge_fade);
		}
	}
	opened = COLOR.a * 2.0 - 1.0;
	if (kind == 0) { colour *= mix(vec3(1.0), far_ground, gone); }
	if (kind == 3) { colour = mix(colour, highlight, dry * smoothstep(0.05, 0.85, UV2.y)); }
	if (card && !FRONT_FACING) { NORMAL = -NORMAL; }      // a leaf card is lit by the normal of its mass from either side; a blade seen from behind is lit from behind, as in Blender
	ALBEDO = vec3(1.0);               // the whole colour is worked out in light()
}

void light() {
	if (!LIGHT_IS_DIRECTIONAL) { }
	else {
		float cosine = dot(NORMAL, LIGHT);
		vec3 tint;
		vec3 base = colour;
		float up = dot(LIGHT, normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz));      // the height of the sun
		if (kind == 2) {              // leaves take no cast shadow from each other: the mass turns by its normals alone
			float l = cosine + (opened - 0.5) * 1.1;
			float half_ = smoothstep(-0.32, 0.16, l);
			float full = smoothstep(0.22, 0.78, l);
			base = mix(base, highlight, full * 0.8);
			tint = mix(0.8 * shade_tint, mix(mix(sun_tint, shade_tint, 0.42), sun_tint, full), half_);
		} else {
			float s = max(cosine, 0.0) * ATTENUATION;
			float lit = smoothstep(step_.x, step_.y, s);
			if (kind == 3) {
				lit *= mix(grass_low.x, 1.0, smoothstep(grass_low.y, grass_low.z, up));
			}
			vec3 sunny = sun_tint;
			if (kind == 1) { sunny = mix(0.5 * (sun_tint + shade_tint), sun_tint, smoothstep(rock_full.x, rock_full.y, s)); }
			tint = mix(shade_tint, sunny, lit);
		}
		// one sun paints the picture: of several directional lights the strongest wins, with its colour and energy
		DIFFUSE_LIGHT = max(DIFFUSE_LIGHT, base * tint * LIGHT_COLOR / PI * smoothstep(-0.05, 0.05, up));      // a sun under the ground lights nothing
	}
}
