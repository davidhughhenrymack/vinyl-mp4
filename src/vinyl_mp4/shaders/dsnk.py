"""DSNK — free-running feedback source and an impaired tape playback path."""
from pathlib import Path

from . import register_shader
from .base import BaseShader, ShaderPass
from .aurora_wave import VERTEX_SHADER

COMMON = """
#version 330
uniform float u_time;
uniform vec3 u_energy;
uniform sampler2D u_signal;
in vec2 v_uv;
out vec4 fragColor;

float hash(vec2 p) {
    vec3 q = fract(p.xyx * vec3(.1031,.1030,.0973));
    q += dot(q,q.yzx+33.33);
    return fract((q.x+q.y)*q.z);
}
float noise(vec2 p) {
    vec2 a = floor(p), f = fract(p);
    f = f*f*(3.-2.*f);
    return mix(mix(hash(a),hash(a+vec2(1,0)),f.x),
               mix(hash(a+vec2(0,1)),hash(a+1.),f.x),f.y);
}
vec2 ph(float a) { return vec2(cos(a),sin(a)); }
"""

# Store signed quadrature components biased by 0.5 in the feedback buffers.
SOURCE = COMMON + """
uniform float u_dt;
void main() {
    float t = u_time;
    float y = v_uv.y;
    float row = floor(y*480.);
    float wander = noise(vec2(y*3.,t*.37))-.5;
    // Free-running horizontal oscillator, pulled back into lock each cycle.
    // Anchor dilation near frame center to avoid dragging the entire raster.
    float drift = .5+.35*sin(t*.193+.97)+.15*sin(t*.347+.58);
    float cycles = mix(.38,4.15,smoothstep(.12,.87,drift));
    float sweep = fract((y-.5)*cycles + .61 + .16*sin(t*.53) + .042*t);
    float pull = exp(-sweep*8.)*(.055+.026*sin(t*.83)+.033*u_energy.x);
    float x = v_uv.x - pull + .064 + .085*wander + .069*sin(t*.46)
              + .028*sin(t*1.24+y*6.) + .002*noise(vec2(floor(row*.5),t*4.));
    float p = fract(x+.05);

    // Carrier phase and amplitude share the same bent time base. The long
    // cyan crest and hot edge stay attached to the trough across scan lines.
    float u = p + .015*sin(11.*p+1.4*y+.52*t) + .009*sin(25.*p-.34*t);
    float trough = u-.354-.022*sin(.57*t);
    float rim = exp(-pow(abs(trough-.043)*106.,2.));
    float crest = exp(-pow(abs(u-.204)*19.,2.));
    float lobe = 1.-smoothstep(.15,.397,abs(p-.324));
    float envelope = lobe*smoothstep(.024,.049,abs(trough));

    // Vary grain size and density with the local signal. Adjacent lines
    // share a burst but have different start times and RF peaks.
    vec2 pos = vec2(x+.72*pull, (floor(row*.5)+.5)/240.);
    vec2 driftUV = vec2(.18*t,-.31*t);
    float cloud = noise(pos*vec2(16.,8.)+driftUV);
    float density = noise(pos*vec2(39.,22.)-driftUV*1.7);
    vec2 warp = vec2(noise(pos*vec2(56.,28.)+driftUV),density);
    vec2 cell = pos*vec2(158.,99.) + warp*1.35 + driftUV*2.;
    float patch = noise(cell);
    float packet = noise(cell*vec2(.47,.61)+17.);
    float rf = noise(pos*vec2(292.,178.)+warp*2.+vec2(2.1*t,-3.7*t));
    float line = floor(row*.5);
    float grain = noise(vec2(pos.x*197.+hash(vec2(line,17.))*53.+3.*t,line+.9*t));
    float fizz = noise(pos*vec2(486.,215.)-warp+vec2(-5.7*t,3.9*t));
    float burst = smoothstep(.493,.76,.29*rf+.23*patch+.16*fizz+.15*density+.27*grain);
    float drive = (.88+.24*u_energy.y)*envelope*(.58+.45*cloud+.57*crest);
    // Low-level chroma leakage remains violet or red in the gaps. Hot
    // bursts lock toward green/cyan with independent phase slips.
    float bias = noise(vec2(14.*u+.21*t,y*3.8-.15*t));
    float leakPhase = 1.55+3.8*(packet-.5)+2.9*(bias-.5);
    float phase = -2.12 + 2.8*(cloud-.5)+3.6*(packet-.5)
                + 3.8*(patch-.5)+1.4*(fizz-.5)+.36*sin(36.*u+.31*t);
    phase = mix(phase, -2.92+1.8*(patch-.5)+1.7*(cloud-.5),crest*.73);
    phase = mix(phase, -.29-1.43*sin(92.*(trough-.043)),rim);
    float level = drive*(.025+.08*packet+.73*burst+.15*crest+.16*rim);
    vec2 chroma = drive*(ph(leakPhase)*(.069+.17*density)*(1.-burst)
                       +ph(phase)*(.38*burst+.082*crest+.28*rim));
    // Delayed, slightly magnified return with edge boost and phase rotation.
    vec2 back = (v_uv-.5)*(1.-.006*u_dt)+.5
              - vec2(.0014+.005*pull,.0015*sin(t*.8))*u_dt;
    vec3 old = texture(u_signal,back).rgb-vec3(0,.5,.5);
    float edge = old.r-texture(u_signal,back-vec2(.004,0)).r;
    vec2 rot = ph((.28+.17*u_energy.y)*u_dt);
    vec2 iq = mat2(rot,vec2(-rot.y,rot.x))*old.gb;
    float keep = pow(.31, u_dt);
    vec3 result = mix(vec3(level,chroma), vec3(old.r+.21*edge,iq),keep);
    fragColor = vec4(result+vec3(.006,.5,.5),1.);
}
"""

PLAYBACK = COMMON + """
uniform vec2 u_resolution;
uniform sampler2D u_sticker;
uniform vec4 u_rect;
uniform float u_opacity;
uniform float u_kick;
vec3 readTape(vec2 uv, float dx) {
    return texture(u_signal,uv+vec2(dx/768.,0)).rgb-vec3(0,.5,.5);
}
void main() {
    float t = u_time, y = v_uv.y;
    float row = floor(y*480.);
    float field = floor(t*59.94)+mod(row,2.);
    float jitter = hash(vec2(row,field))-.5;
    float roll = fract(.36+.055*t+.064*sin(.64*t));
    float d = abs(fract(y-roll+.5)-.5);
    float width = .024+.032*noise(vec2(t*.54,19.));
    float bad = 1.-smoothstep(width,width+.007,d+.005*jitter);
    float head = 1.-smoothstep(.009,.024,y+.005*jitter);
    float bend = noise(vec2(row*.031,t*2.4))-.5;
    float slip = exp(-max(0.,y-roll)*43.)*step(roll,y);
    float shift = .007*bend + jitter*(.00065+.012*bad+.086*head)
                + slip*(.037+.059*u_energy.x) + head*.07;
    // Pull the raster on impact, then relax with the kick envelope.
    shift += u_kick*(.009+.017*sin(8.*y+.8*t)+.034*slip);
    vec2 uv = vec2(v_uv.x+shift,y);
    vec3 s = readTape(uv,0.);
    float left = readTape(uv,-1.).r;
    float lum = .67*s.r+.19*left+.14*readTape(uv,1.).r;
    lum += .22*(left-readTape(uv,-3.).r);
    // Chroma arrives late, narrower bandwidth than luma, with line crosstalk.
    vec2 iq = .49*readTape(uv,0.).gb+.21*readTape(uv,-1.).gb
            + .13*readTape(uv,1.).gb+.06*readTape(uv,-3.).gb
            + .11*readTape(uv+vec2(0,1./480.),-1.).gb;
    float error = bend*.65+jitter*(.12+.32*u_energy.z)+slip*4.;
    vec2 r = ph(error);
    iq = mat2(r,vec2(-r.y,r.x))*iq*1.56;
    iq += ph(3.14159*row+1188.*uv.x)*(s.r-left)*.42;
    vec3 rgb = vec3(lum*.88)+vec3(.956*iq.x+.621*iq.y,
                 -.272*iq.x-.647*iq.y,-1.106*iq.x+1.703*iq.y);
    // Yellow is underexposed in the overdriven decoder. Restore brightness
    // selectively along the yellow axis of the I/Q plane.
    float warm = max(0.,dot(iq,vec2(.72,-.694)));
    float yellow = smoothstep(.46,.94,warm/max(.001,length(iq)));
    rgb += vec3(1.06,.96,.015)*yellow*warm*.55;
    rgb *= .96+.22*u_kick+.09*u_energy.y;
    if (u_opacity > .001) {
        vec2 st = (vec2(v_uv.x,1.-y)-u_rect.xy)/u_rect.zw;
        if (all(greaterThanEqual(st,vec2(0.))) && all(lessThanEqual(st,vec2(1.)))) {
            st.x += jitter*.010*pow(u_kick,2.4);
            vec4 sticker = texture(u_sticker,st);
            vec3 screen = 1.-(1.-rgb)*(1.-sticker.rgb);
            rgb = mix(rgb,mix(sticker.rgb,screen,.45),sticker.a*u_opacity);
        }
    }
    // Loss of tracking suppresses color and exposes streaks of white RF noise.
    float streak = noise(vec2(uv.x*36.+hash(vec2(floor(row*.5),floor(t*30.)))*218.,floor(row*.5)+floor(t*30.)*19.));
    float snow = smoothstep(.78,.91,streak);
    float opacity = .60+.19*sin(t*.76+.8)+.08*cos(t*1.41);
    float loss = max(bad*opacity,head*.65);
    rgb = mix(rgb,vec3(.009+.86*snow),loss);
    rgb += .55*smoothstep(.976-.022*u_energy.z,1.,streak)*(.3+u_energy.z);
    rgb *= vec3(1.07,1.12,1.03);
    rgb *= .94+.06*cos(6.283*y*min(480.,u_resolution.y*.44));
    fragColor = vec4(rgb+vec3(.006,.002,.013),1.);
}
"""


@register_shader
class DsnkShader(BaseShader):
    name = "DSNK"
    main_pass = ShaderPass(vertex_source=VERTEX_SHADER, fragment_source=PLAYBACK)
    buffer_pass = ShaderPass(vertex_source=VERTEX_SHADER, fragment_source=SOURCE)
    needs_previous_frame = True
    photo = Path(__file__).with_name("lp.jpg")
    label = Path(__file__).with_name("dsnk-mark.png")

    def set_uniforms(self, program, time, energy_low, energy_mid, energy_high,
                     hue_offset, resolution, contrast=1., track_signals=None, **kwargs):
        program["u_signal"].value = 3
        program["u_time"].value = time
        program["u_energy"].value = (energy_low, energy_mid, energy_high)
        if "u_resolution" in program:
            program["u_resolution"].value = resolution
