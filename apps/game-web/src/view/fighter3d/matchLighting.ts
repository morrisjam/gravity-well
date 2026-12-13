import * as THREE from 'three';
import { fighterLighting } from './lighting';
import type { FighterShading } from './toonMaterials';

/** The stage and the actors have different lenses and origins. Carry the
 * throat's screen position into the actors' scene, behind their silhouettes.
 * Keep the gameplay lights untouched, including during a cut or a skip. */
export class MatchLighting implements FighterShading {
  readonly wellPosition = new THREE.Vector3();
  readonly fragmentShader = MATCH_FRAGMENT;

  update(backdrop: THREE.PerspectiveCamera, lens: THREE.OrthographicCamera | THREE.PerspectiveCamera): void {
    lens.updateMatrixWorld();
    // Pick a point beyond the actors, then use its projected depth to
    // put the core on the same sightline through either camera.
    const depth = this.wellPosition.set(0, 0, -64).applyMatrix4(lens.projectionMatrix).z;
    this.wellPosition.copy(fighterLighting.wellPosition).project(backdrop).setZ(depth).unproject(lens);
  }
}

// Keep the cel shapes, with more room between polished edges and dark
// joints than at play distance. Only the match cutaway loads this shader.
const MATCH_FRAGMENT = /* glsl */ `
  uniform vec3 uColor;
  uniform vec3 uKeyDirection;
  uniform vec3 uKeyColor;
  uniform vec3 uRimColor;
  uniform vec3 uWellPosition;
  uniform vec3 uWellColor;
  uniform float uSpecular;
  varying vec3 vWorldNormal;
  varying vec3 vWorldPosition;
  void main() {
    vec3 n = normalize(vWorldNormal);
    vec3 v = isOrthographic ? vec3(viewMatrix[0].z, viewMatrix[1].z, viewMatrix[2].z)
                            : normalize(cameraPosition - vWorldPosition);
    vec3 source = normalize(uWellPosition - vWorldPosition);
    vec3 across = source - v * dot(source, v);
    // Over the core the backlight wraps evenly, then favours one side
    // continuously as the fighter moves off-axis.
    float offset = length(across);
    float toward = dot(n, across) / max(offset, 0.12);
    float edge = 1.0 - clamp(dot(n, v), 0.0, 1.0);
    float facing = mix(1.0, smoothstep(-0.08, 0.74, toward), smoothstep(0.02, 0.18, offset));

    // A high, broad key models the face. Keep the planes below it cool.
    vec3 key = normalize(uKeyDirection + vec3(0.0, 0.54, -0.29));
    float nl = dot(n, key);
    float mid = smoothstep(-0.18, 0.14, nl);
    float lit = smoothstep(0.44, 0.68, nl);
    vec3 shade = mix(vec3(0.16, 0.18, 0.26), vec3(0.45, 0.49, 0.62), mid);
    vec3 colour = uColor * uKeyColor * mix(shade, vec3(0.88), lit);
    float sky = smoothstep(-0.25, 0.95, n.y);
    colour += uRimColor * ((0.042 + uColor * 0.29) * sky + 0.016 * (1.0 - lit));

    // Broad plate reflection with a smaller, softened glint.
    float nh = max(0.0, dot(n, normalize(key + v)));
    colour += uKeyColor * uSpecular * (0.27 * smoothstep(0.80, 0.96, nh)
        + 0.58 * smoothstep(0.96, 0.995, nh));

    // Reflected light picks up the plate colour. Only the grazing edge
    // facing the Well catches its bright core.
    float bounce = smoothstep(-0.2, 0.7, toward);
    colour += uWellColor * (0.028 + uColor * 0.60) * bounce;
    // The large luminous disc reflects as a soft strip on polished planes.
    float polished = smoothstep(0.0, 0.18, uSpecular);
    float sheen = smoothstep(0.25, 0.72, toward) * (1.0 - smoothstep(0.78, 1.0, toward));
    colour += uWellColor * sheen * (0.04 + 0.24 * polished);
    colour += uWellColor * facing * (0.58 * smoothstep(0.24, 0.70, edge)
        + 0.68 * smoothstep(0.64, 0.93, edge));
    colour += uRimColor * (0.17 + 0.42 * sky) * smoothstep(0.45, 0.87, edge);
    // Spill near the throat gives flat surfaces a gradient as they pass
    // over the light. Keep it off the shadow side of the fighter.
    float spill = isOrthographic ? 0.0 : 1.0 - smoothstep(0.05, 0.39, offset);
    colour += uWellColor * (0.026 + 0.085 * polished) * spill * spill;
    vec3 peak = max(colour - 0.68, vec3(0.0));
    colour = min(colour, vec3(0.68)) + peak / (1.0 + peak / 0.32);
    gl_FragColor = vec4(colour, 1.0);
    #include <colorspace_fragment>
  }
`;
