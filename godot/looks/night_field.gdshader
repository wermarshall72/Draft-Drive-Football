shader_type canvas_item;
// The field under the lights, seen from the stands. Everything is measured in yards.
uniform float camera = 50.0;    // the yard line at the middle of the screen
uniform float aspect = 1.78;
uniform float far_y = 0.17;     // the far sideline, as a part of the screen's height
uniform float near_y = 0.62;    // the near one
uniform sampler2D numbers : filter_linear_mipmap;

const float HORIZON = -0.35;
const float WIDE = 22.8;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

float line(float at, float width, float blur) { return 1.0 - smoothstep(width, width + blur, abs(at)); }

void fragment() {
	vec2 uv = UV;
	vec3 color;
	if (uv.y > far_y) {
		float depth = 1.0 / (uv.y - HORIZON);
		float near_depth = 1.0 / (near_y - HORIZON), far_depth = 1.0 / (far_y - HORIZON);
		float across = (depth - near_depth) / (far_depth - near_depth) * 53.3;
		float yard = camera + (uv.x - 0.5) * aspect * depth * WIDE;
		float blur = depth * 0.055;
		float stripe = step(0.5, fract(yard / 10.0));
		vec3 grass = mix(vec3(0.055, 0.265, 0.165), vec3(0.075, 0.325, 0.195), stripe);
		grass *= 0.93 + 0.14 * hash(floor(vec2(yard * 5.0, across * 5.0)));
		float marks = 0.0;
		if (across > 0.0 && across < 53.3 && yard > -0.2 && yard < 100.2) {
			marks = line(fract(yard / 5.0 + 0.5) * 5.0 - 2.5, 0.09, blur) * 0.62;
			float hash_marks = line(across - 20.0, 0.5, 0.2) + line(across - 33.3, 0.5, 0.2);
			marks = max(marks, line(fract(yard + 0.5) - 0.5, 0.05, blur) * min(hash_marks, 1.0) * 0.5);
			vec2 spot = vec2(fract(yard / 10.0 + 0.5), (across - 40.5) / 9.0);
			float ten = floor(yard / 10.0 + 0.5);
			if (ten >= 1.0 && ten <= 9.0 && abs(spot.y) < 0.5) {
				float which = ten <= 5.0 ? ten : 10.0 - ten;
				marks = max(marks, texture(numbers, vec2((which - 1.0 + spot.x) / 5.0, 0.5 - spot.y)).a * 0.62);
			}
		}
		if (yard < 0.0) grass = vec3(0.09, 0.13, 0.42);
		if (yard > 100.0) grass = vec3(0.55, 0.16, 0.16);
		marks = max(marks, max(line(across - 53.8, 0.5, 0.3), line(across + 0.5, 0.5, 0.3)) * 0.75);
		color = mix(grass, vec3(0.86, 0.95, 0.9), marks);
		// two pools of light
		float pool = exp(-pow((uv.x - 0.42) * 1.7, 2.0) - pow((uv.y - 0.34) * 3.2, 2.0));
		color *= 0.42 + 0.95 * pool;
	} else {
		float up = (far_y - uv.y) / far_y;
		color = mix(vec3(0.075, 0.085, 0.16), vec3(0.02, 0.025, 0.06), up);
		vec2 seat = vec2(uv.x * aspect, uv.y) * 95.0;
		seat.x += 0.5 * mod(floor(seat.y), 2.0);
		float who = hash(floor(seat));
		float head = 1.0 - smoothstep(0.24, 0.42, length(fract(seat) - 0.5));
		vec3 shirt = who < 0.5 ? vec3(0.16, 0.21, 0.5) : who < 0.72 ? vec3(0.5, 0.4, 0.12) : vec3(0.24, 0.26, 0.36);
		color = mix(color, shirt * (0.28 + 0.34 * hash(floor(seat) + 7.0)), head * step(0.12, up));
		color = mix(color, vec3(0.03, 0.04, 0.08), 1.0 - smoothstep(0.08, 0.12, up));
	}
	float beam = exp(-abs(uv.x - 0.16 - uv.y * 0.42) * 7.0) + exp(-abs(uv.x - 0.84 + uv.y * 0.42) * 7.0);
	color += vec3(0.55, 0.72, 0.95) * beam * 0.10 * smoothstep(0.62, 0.0, uv.y);
	color *= 1.0 - 0.72 * smoothstep(near_y - 0.16, 0.95, uv.y);
	COLOR = vec4(color, 1.0);
}
