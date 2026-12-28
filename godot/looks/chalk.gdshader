shader_type canvas_item;
// Chalk grain: bright marks lose a little to the board, and old wiped chalk hangs in the dark.
uniform sampler2D screen : hint_screen_texture, filter_linear;

float hash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void fragment() {
	vec3 seen = texture(screen, SCREEN_UV).rgb;
	vec2 p = UV / vec2(length(dFdx(UV)), length(dFdy(UV))) * (720.0 * length(dFdy(UV)));
	vec3 board = vec3(0.125, 0.208, 0.184);
	float bright = smoothstep(0.45, 0.85, max(seen.r, max(seen.g, seen.b)));
	float grain = smoothstep(0.62, 0.95, noise(p * vec2(0.9, 1.3)) * 0.6 + hash(floor(p * 1.2)) * 0.45);
	vec3 color = mix(seen, board, bright * grain * 0.17);
	float dust = noise(p * vec2(0.006, 0.02) + 3.0) * noise(p * vec2(0.02, 0.05));
	color += dust * 0.075;
	vec2 away = UV - 0.5;
	color *= 1.0 - dot(away, away) * 0.45;
	COLOR = vec4(color, 1.0);
}
