shader_type canvas_item;
// The last pass over everything: worn paint, scratches, and dark corners. Bright letters are left alone.
uniform sampler2D screen : hint_screen_texture, filter_linear;
uniform float wear = 0.5;

float hash(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void fragment() {
	vec3 color = texture(screen, SCREEN_UV).rgb;
	float tall = length(dFdy(UV));
	vec2 p = UV / vec2(length(dFdx(UV)), tall) * 720.0 * tall;
	float bright = max(color.r, max(color.g, color.b)) - 0.4 * (max(color.r, max(color.g, color.b)) - min(color.r, min(color.g, color.b)));
	float words = max(smoothstep(0.62, 0.8, bright), smoothstep(0.86, 0.96, max(color.r, max(color.g, color.b))));
	float blotch = noise(p * 0.018) * 0.6 + noise(p * 0.07) * 0.4;
	float speck = smoothstep(0.80, 0.96, noise(p * 0.55) * 0.55 + blotch * 0.55);
	float along = p.x * 0.42 + p.y;
	float scratch = smoothstep(0.985, 1.0, noise(vec2(along * 0.75, p.x * 0.012 - p.y * 0.005))) * step(0.45, blotch);
	color *= 1.0 - wear * (1.0 - words) * (0.34 * (1.0 - blotch) + 0.45 * speck);
	color += wear * (1.0 - words) * scratch * 0.13;
	vec2 away = UV - 0.5;
	color *= 1.0 - dot(away, away) * (0.12 + 0.43 * min(wear, 1.0));
	COLOR = vec4(color, 1.0);
}
