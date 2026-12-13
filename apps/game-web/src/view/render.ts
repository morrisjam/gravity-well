import * as THREE from 'three';
import type {
  PlayerId,
  RenderSnapshot,
} from '../sim/types';
import type { SceneContext } from './scene';
import { DUNK_RECOVERY_ARC_DEPTH, DUNK_RECOVERY_MIN_SCALE } from '../sim/constants';
import {
  createCharacterVisualHandle,
  disposeCharacterVisualNode,
  getCharacterVisualKey,
  getCharacterVisualShake,
  updateCharacterVisualHandle,
} from './characterVisual';
import { extractCombatVfxEvents } from './vfx/events';
import { orbitCameraPitchDegrees, usesRiggedFighter } from './fighter3d/preferences';
import { fighterLighting, fighterView } from './fighter3d/lighting';
import { createWellPulse, type WellPulse } from './wellPulse';
import {
  clearCombatVfxRuntime,
  disposeCombatVfxRuntime,
  emitCombatVfxEvents,
  updateCombatVfxRuntime,
} from './vfx/runtime';
import { disposeImageTextureLibrary } from './assets/imageTextureLibrary';
import {
  resolveStageCameraPitchDegrees,
  resolveWormholeCoreOpacity,
  resolveWormholeLayerDepth,
  resolveWormholeParticleDepth,
} from './stagePresentation';
import { disposeStageModelRuntime } from './stageModelRuntime';
import {
  resolvePlayerIndicatorPresentation,
} from './actionReadability';
import {
  advanceCameraZoom,
  frameRiggedPair,
  cameraDampingAlpha,
  fitCombatCameraDistance,
  forecastCameraBoundary,
  syncCameraTrackToWorld,
} from './cameraTracking';

const LIVE_PROJECTILE_IDS = new Set<number>();
/** A fighter lost to the well shrinks by this share by the bottom; sprites also sink this far. */
const LOST_SHRINK = 0.75;
const LOST_SPRITE_DEPTH = 60;

function updateWormholeBackdrop(context: SceneContext, snapshot: RenderSnapshot): void {
  const backdrop = context.wormholeBackdrop;
  if (!backdrop.group.visible) {
    return;
  }

  const effectSpeed = typeof backdrop.group.userData.effectSpeed === 'number'
    ? backdrop.group.userData.effectSpeed as number
    : 1;
  const effectOpacity = typeof backdrop.group.userData.effectOpacity === 'number'
    ? backdrop.group.userData.effectOpacity as number
    : 0.8;
  const effectCoreOpacity = typeof backdrop.group.userData.effectCoreOpacity === 'number'
    ? backdrop.group.userData.effectCoreOpacity as number
    : 0.14;
  const effectDepthTravel = typeof backdrop.group.userData.effectDepthTravel === 'number'
    ? backdrop.group.userData.effectDepthTravel as number
    : 0;
  const luminousWormhole = backdrop.group.userData.effectId === 'wormhole_luminous_v2';
  const launchActive = snapshot.players.P1.helpless > 0 || snapshot.players.P2.helpless > 0;
  const time = snapshot.gameTime * effectSpeed;

  backdrop.group.rotation.set(0, 0, 0);
  backdrop.group.position.set(0, 0, 0);

  backdrop.core.rotation.z = luminousWormhole ? time * 0.018 : 0;
  backdrop.core.position.z = -185;
  backdrop.core.visible = !luminousWormhole;
  const corePulse = 1 + Math.sin(time * 1.25) * 0.03;
  backdrop.core.scale.setScalar(corePulse);
  const coreMaterial = backdrop.core.material as THREE.MeshBasicMaterial;
  coreMaterial.opacity = resolveWormholeCoreOpacity(effectOpacity, effectCoreOpacity, time);

  backdrop.rings.forEach((ring, index) => {
    ring.visible = !luminousWormhole;
    const baseScale = ring.userData.baseScale as number;
    const baseDepth = ring.userData.baseDepth as number;
    const scalePulse = 1 + Math.sin(time * (0.55 + index * 0.025) + index * 0.35) * 0.015;
    ring.rotation.z = 0;
    ring.position.z = resolveWormholeLayerDepth({
      baseDepth,
      layerIndex: index,
      gameTime: snapshot.gameTime,
      effectSpeed,
      depthTravel: effectDepthTravel,
    });
    ring.scale.setScalar(baseScale * scalePulse);
    const material = ring.material as THREE.MeshBasicMaterial;
    material.opacity = effectOpacity * (0.03 + (backdrop.rings.length - index) * 0.01 + Math.abs(Math.sin(time * 0.8 + index)) * 0.01);
  });

  backdrop.spiralArms.forEach((arm, index) => {
    arm.visible = !luminousWormhole;
    const baseRotation = arm.userData.baseRotation as number;
    const rotationSpeed = arm.userData.rotationSpeed as number;
    arm.rotation.z = baseRotation + time * rotationSpeed;
    const material = arm.material as THREE.MeshBasicMaterial;
    material.opacity = effectOpacity * (0.06 + (backdrop.spiralArms.length - index) * 0.012 + Math.abs(Math.sin(time * 0.9 + index)) * 0.025);
  });

  backdrop.particles.rotation.z = time * 0.02;
  backdrop.particles.rotation.y = 0;
  const particlePositions = backdrop.particles.geometry.getAttribute('position') as THREE.BufferAttribute;
  const particleBaseDepths = backdrop.particles.userData.baseDepths as Float32Array | undefined;
  if (particleBaseDepths && particlePositions.count === particleBaseDepths.length) {
    const positions = particlePositions.array as Float32Array;
    for (let index = 0; index < particleBaseDepths.length; index += 1) {
      positions[index * 3 + 2] = resolveWormholeParticleDepth({
        baseDepth: particleBaseDepths[index] ?? -198,
        gameTime: snapshot.gameTime,
        effectSpeed,
        depthTravel: effectDepthTravel,
        launchActive,
      });
    }
    particlePositions.needsUpdate = true;
  }
  const particleMaterial = backdrop.particles.material as THREE.PointsMaterial;
  particleMaterial.opacity = effectOpacity * (
    0.28
    + Math.abs(Math.sin(time * 0.7)) * 0.08
    + (launchActive ? 0.12 : 0)
  );
}

function ensurePlayerVisual(
  context: SceneContext,
  playerId: PlayerId,
  characterId: RenderSnapshot['players']['P1']['characterId'],
  opponentCharacterId: RenderSnapshot['players']['P1']['characterId'],
): void {
  const current = context.playerVisuals[playerId];
  if (current.characterId === characterId && current.visualKey === getCharacterVisualKey(characterId, playerId, opponentCharacterId)) {
    return;
  }

  context.scene.remove(current.node);
  disposeCharacterVisualNode(current.node);
  const next = createCharacterVisualHandle(characterId, playerId, opponentCharacterId);
  context.playerVisuals[playerId] = next;
  context.playerMeshes[playerId] = next.node;
  context.scene.add(next.node);
}

function updatePlayerMeshes(context: SceneContext, snapshot: RenderSnapshot): void {
  const p1 = snapshot.players.P1;
  const p2 = snapshot.players.P2;
  ensurePlayerVisual(context, 'P1', p1.characterId, p2.characterId);
  ensurePlayerVisual(context, 'P2', p2.characterId, p1.characterId);
  // Sprites dip and shrink along an arc while dunked; rigged fighters plunge into the well
  // themselves (riggedFighter.ts).
  const p1Arc = p1.recovering > 0 && !usesRiggedFighter(p1.characterId) ? Math.sin(p1.recoveryProgress * Math.PI) : 0;
  const p2Arc = p2.recovering > 0 && !usesRiggedFighter(p2.characterId) ? Math.sin(p2.recoveryProgress * Math.PI) : 0;
  // Lost to the well at the round's end (roundCeremony.ts): shrinking into the throat's
  // light and gone at the bottom. Rigged fighters also drop and tumble themselves.
  const p1Lost = p1.wellFall ?? 0;
  const p2Lost = p2.wellFall ?? 0;
  const p1Z = -p1Arc * DUNK_RECOVERY_ARC_DEPTH - (usesRiggedFighter(p1.characterId) ? 0 : LOST_SPRITE_DEPTH * p1Lost);
  const p2Z = -p2Arc * DUNK_RECOVERY_ARC_DEPTH - (usesRiggedFighter(p2.characterId) ? 0 : LOST_SPRITE_DEPTH * p2Lost);
  const p1Scale = (1 - p1Arc * (1 - DUNK_RECOVERY_MIN_SCALE)) * (1 - LOST_SHRINK * p1Lost * p1Lost);
  const p2Scale = (1 - p2Arc * (1 - DUNK_RECOVERY_MIN_SCALE)) * (1 - LOST_SHRINK * p2Lost * p2Lost);

  const p1Mesh = context.playerMeshes.P1;
  p1Mesh.position.set(p1.pos.x, p1.pos.y, p1Z);
  p1Mesh.scale.setScalar(p1Scale);
  p1Mesh.visible = p1Lost < 1;
  updateCharacterVisualHandle(context.playerVisuals.P1, p1, p2, snapshot.gameTime, snapshot.winner);

  const p2Mesh = context.playerMeshes.P2;
  p2Mesh.position.set(p2.pos.x, p2.pos.y, p2Z);
  p2Mesh.scale.setScalar(p2Scale);
  p2Mesh.visible = p2Lost < 1;
  updateCharacterVisualHandle(context.playerVisuals.P2, p2, p1, snapshot.gameTime, snapshot.winner);
}

function setIndicatorState(
  indicator: THREE.Group,
  x: number,
  y: number,
  opacity: number,
  scale: number,
  rotation: number,
  color: string,
): void {
  const visible = opacity > 0.01;
  indicator.visible = visible;
  if (!visible) {
    return;
  }

  indicator.position.set(x, y, 0.28);
  indicator.rotation.z = rotation;
  indicator.scale.setScalar(scale);
  indicator.traverse((child) => {
    if (child instanceof THREE.Mesh && child.material instanceof THREE.MeshBasicMaterial) {
      child.material.opacity = THREE.MathUtils.clamp(opacity, 0, 1);
      child.material.color.set(color);
    }
  });
}

export function updatePlayerIndicators(context: Pick<SceneContext, 'playerIndicators'>, snapshot: RenderSnapshot): void {
  const playerIds: PlayerId[] = ['P1', 'P2'];
  for (const playerId of playerIds) {
    const player = snapshot.players[playerId];
    const indicators = context.playerIndicators[playerId];
    for (const indicator of Object.values(indicators)) {
      indicator.visible = false;
    }

    // Rigged 3D fighters carry these reads in their own effects (charge, strike, guard
    // and exposed cues in src/view/fighter3d), so the geometric markers stay hidden.
    if (usesRiggedFighter(player.characterId)) {
      continue;
    }
    const presentation = resolvePlayerIndicatorPresentation(player, snapshot.gameTime);
    if (!presentation) {
      continue;
    }

    const id = presentation.indicatorId;
    const indicator = indicators[id];
    const [baseRotation] = indicator.userData.motion as [number, number];
    setIndicatorState(
      indicator,
      player.pos.x,
      player.pos.y,
      presentation.opacity,
      presentation.scale,
      baseRotation,
      presentation.color,
    );
  }
}

function getProjectilePalette(ownerId: PlayerId, visualId: string): { base: string; emissive: string } {
  if (visualId.includes('duelist')) {
    return {
      base: ownerId === 'P1' ? '#d5f6ff' : '#ffdbe9',
      emissive: ownerId === 'P1' ? '#4ad3ff' : '#ff6fa3',
    };
  }
  if (visualId.includes('ace')) {
    return {
      base: ownerId === 'P1' ? '#ffffff' : '#ffe9ff',
      emissive: ownerId === 'P1' ? '#8e7dff' : '#ff8be5',
    };
  }
  if (visualId === 'bell_shard') {
    return {
      base: ownerId === 'P1' ? '#fff1c8' : '#ffe6d0',
      emissive: ownerId === 'P1' ? '#ffd98a' : '#ffb87a',
    };
  }
  if (visualId.includes('warden')) {
    return {
      base: ownerId === 'P1' ? '#e6f0ff' : '#ffe2f4',
      emissive: ownerId === 'P1' ? '#5bb0ff' : '#ff5ca4',
    };
  }
  return {
    base: '#ffffff',
    emissive: ownerId === 'P1' ? '#58b6ff' : '#ff74b8',
  };
}

let shardGlow: THREE.Texture | null = null;

/** A radial falloff, drawn once and shared by every shard's glow. */
function shardGlowTexture(): THREE.Texture {
  if (shardGlow) return shardGlow;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const g = canvas.getContext('2d')!;
  const gradient = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  gradient.addColorStop(0, 'rgba(255,255,255,0.9)');
  gradient.addColorStop(0.35, 'rgba(255,255,255,0.35)');
  gradient.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gradient;
  g.fillRect(0, 0, 64, 64);
  shardGlow = new THREE.CanvasTexture(canvas);
  return shardGlow;
}

function createProjectileMesh(context: SceneContext, ownerId: PlayerId, visualId: string): THREE.Mesh {
  const palette = getProjectilePalette(ownerId, visualId);
  // The Bell's shard: a long pale-gold crystal, turned along its flight in the update.
  const shard = visualId === 'bell_shard';
  const mesh = new THREE.Mesh(
    shard ? new THREE.OctahedronGeometry(0.8).scale(1.9, 0.55, 0.55) : new THREE.SphereGeometry(0.52, 12, 12),
    new THREE.MeshStandardMaterial({
      color: palette.base,
      emissive: palette.emissive,
      emissiveIntensity: 2.2,
    }),
  );
  if (shard) {
    // A soft gold glow round the crystal, so it reads at game size.
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({
      map: shardGlowTexture(), color: palette.emissive, transparent: true, opacity: 0.85,
      blending: THREE.AdditiveBlending, depthWrite: false,
    }));
    glow.scale.set(3.6, 3.6, 1);
    mesh.add(glow);
  }
  context.scene.add(mesh);
  return mesh;
}

function disposeProjectileMesh(mesh: THREE.Mesh): void {
  // The glow's texture is shared, so only its material goes.
  for (const child of mesh.children) {
    if (child instanceof THREE.Sprite) child.material.dispose();
  }
  mesh.geometry.dispose();
  if (Array.isArray(mesh.material)) {
    mesh.material.forEach((material) => material.dispose());
    return;
  }
  mesh.material.dispose();
}

function updateProjectileMeshes(context: SceneContext, snapshot: RenderSnapshot): void {
  LIVE_PROJECTILE_IDS.clear();

  for (const projectile of snapshot.projectiles) {
    LIVE_PROJECTILE_IDS.add(projectile.id);
    let mesh = context.projectileMeshes.get(projectile.id);
    if (!mesh) {
      mesh = createProjectileMesh(context, projectile.ownerId, projectile.visualId);
      mesh.position.set(projectile.pos.x, projectile.pos.y, 0.4);
      context.projectileMeshes.set(projectile.id, mesh);
    }
    const dx = projectile.pos.x - mesh.position.x;
    const dy = projectile.pos.y - mesh.position.y;
    if (projectile.visualId === 'bell_shard' && dx * dx + dy * dy > 1e-6) mesh.rotation.z = Math.atan2(dy, dx);
    mesh.position.set(projectile.pos.x, projectile.pos.y, 0.4);
    const pulse = 1 + Math.sin(snapshot.gameTime * 30 + projectile.id) * 0.12;
    mesh.scale.setScalar(pulse);
    const material = mesh.material as THREE.MeshStandardMaterial;
    const flicker = Math.abs(Math.sin(snapshot.gameTime * 22 + projectile.id));
    // The shard glows gold rather than white-hot; its halo carries the brightness.
    material.emissiveIntensity = projectile.visualId === 'bell_shard' ? 0.9 + flicker * 0.4 : 2.1 + flicker * 0.8;
  }

  for (const [id, mesh] of context.projectileMeshes.entries()) {
    if (LIVE_PROJECTILE_IDS.has(id)) {
      continue;
    }
    context.scene.remove(mesh);
    disposeProjectileMesh(mesh);
    context.projectileMeshes.delete(id);
  }
}

// Prefer close combat framing, but let the containment fit pull back as far
// as necessary for both fighters and the current viewport.
const NEUTRAL_CAMERA_MIN_Z = 52;
/** Impact shake at full strength, as a fraction of the camera's distance. */
const IMPACT_SHAKE_SCALE = 0.012;
export type CombatCameraContext = Pick<SceneContext,
  'camera' | 'arenaCamera' | 'cameraTarget' | 'lookAtTarget' | 'cameraPlayerTracks' | 'launchCameraActive'
  | 'cameraZoomState' | 'cameraRenderedPitchDegrees' | 'cameraPitchDegrees'
  | 'cameraLaunchPitchBoostDegrees' | 'cameraLookAtYOffset'>;

export function updateCamera(context: CombatCameraContext, snapshot: RenderSnapshot, deltaSeconds: number, reset: boolean): THREE.PerspectiveCamera | THREE.OrthographicCamera {
  const launchActive = snapshot.players.P1.helpless > 0 || snapshot.players.P2.helpless > 0;
  context.launchCameraActive = launchActive;
  const { P1, P2 } = snapshot.players;
  const riggedPair = usesRiggedFighter(P1.characterId) && usesRiggedFighter(P2.characterId);
  const forecasts = (['P1', 'P2'] as const).map((id) => {
    const actor = snapshot.players[id];
    const target = snapshot.players[id === 'P1' ? 'P2' : 'P1'];
    const track = context.cameraPlayerTracks[id];
    // A boost aimed into the opponent can stop on contact long before it
    // crosses the arena. Keep full anticipation for a real launch.
    const pursuing = riggedPair && actor.helpless <= 0 && actor.superBoost > 0
      && actor.presentationAction === 'dunk'
      && (actor.pos.x - track.x) * (target.pos.x - actor.pos.x)
        + (actor.pos.y - track.y) * (target.pos.y - actor.pos.y) > 0;
    return forecastCameraBoundary(actor.pos, track, reset ? 0 : deltaSeconds,
      actor.helpless > 0 || actor.superBoost > 0, pursuing ? 0.32 : riggedPair ? 0.8 : 1);
  });

  syncCameraTrackToWorld(context.cameraPlayerTracks.P1, snapshot.players.P1.pos.x, snapshot.players.P1.pos.y);
  syncCameraTrackToWorld(context.cameraPlayerTracks.P2, snapshot.players.P2.pos.x, snapshot.players.P2.pos.y);
  const p1 = context.cameraPlayerTracks.P1;
  const p2 = context.cameraPlayerTracks.P2;
  let minX = Math.min(p1.x, p2.x);
  let maxX = Math.max(p1.x, p2.x);
  let minY = Math.min(p1.y, p2.y);
  let maxY = Math.max(p1.y, p2.y);
  for (const forecast of forecasts) {
    if (!forecast) continue;
    const weight = forecast.weight ** 2;
    minX = Math.min(minX, minX + (forecast.destination.x - minX) * weight);
    maxX = Math.max(maxX, maxX + (forecast.destination.x - maxX) * weight);
    minY = Math.min(minY, minY + (forecast.destination.y - minY) * weight);
    maxY = Math.max(maxY, maxY + (forecast.destination.y - maxY) * weight);
  }
  const { camera, arenaCamera, lookAtTarget } = context;
  const aspect = camera.aspect;
  lookAtTarget.z = 0;
  // Parallel projection already exposes the depth of the funnel. A shallower,
  // fixed pitch keeps its throat visible and the vertical scale constant.
  if (riggedPair) {
    context.cameraRenderedPitchDegrees = resolveStageCameraPitchDegrees(
      context.cameraPitchDegrees * 0.5 + orbitCameraPitchDegrees(), 0, false,
    );
    const pitch = THREE.MathUtils.degToRad(context.cameraRenderedPitchDegrees);
    const launchTarget = P1.presentationAction === 'launch' ? p2 : P2.presentationAction === 'launch' ? p1 : undefined;
    const edge = Math.min(forecasts[0]?.secondsToEdge ?? Infinity, forecasts[1]?.secondsToEdge ?? Infinity);
    context.cameraZoomState = frameRiggedPair(p1, p2, { minX, maxX, minY, maxY }, lookAtTarget,
      reset ? null : context.cameraZoomState, aspect, pitch, context.cameraLookAtYOffset, deltaSeconds, edge, launchTarget);
    const height = context.cameraZoomState.distance;
    const half = height / 2;
    arenaCamera.left = -half * aspect;
    arenaCamera.right = half * aspect;
    arenaCamera.top = half;
    arenaCamera.bottom = -half;
    arenaCamera.updateProjectionMatrix();
    // Lens size is independent of camera depth. Keep the clip planes fixed.
    context.cameraTarget.set(lookAtTarget.x, lookAtTarget.y - Math.sin(pitch) * 160, Math.cos(pitch) * 160);
    arenaCamera.position.copy(context.cameraTarget);
    arenaCamera.lookAt(lookAtTarget);
    fighterView.pitch = pitch;
    return arenaCamera;
  }

  // Sprite matches retain the stage's perspective camera and launch tilt.
  const targetPitchDegrees = resolveStageCameraPitchDegrees(context.cameraPitchDegrees,
    context.cameraLaunchPitchBoostDegrees, launchActive);
  context.cameraRenderedPitchDegrees = reset ? targetPitchDegrees
    : context.cameraRenderedPitchDegrees + (targetPitchDegrees - context.cameraRenderedPitchDegrees)
      * cameraDampingAlpha(deltaSeconds, 3);
  const pitchDegrees = context.cameraRenderedPitchDegrees;
  const pitch = THREE.MathUtils.degToRad(pitchDegrees);
  const alpha = reset ? 1 : cameraDampingAlpha(deltaSeconds);
  lookAtTarget.x += ((minX + maxX) * 0.5 - lookAtTarget.x) * alpha;
  lookAtTarget.y += ((minY + maxY) * 0.5 + context.cameraLookAtYOffset - lookAtTarget.y) * alpha;
  const fitOptions = {
    players: [p1, p2], center: lookAtTarget, pitchDegrees, verticalFovDegrees: camera.fov, aspect,
    minDistance: NEUTRAL_CAMERA_MIN_Z / Math.cos(pitch) / Math.min(1, Math.max(0.1, aspect)),
  };
  const combatDistance = fitCombatCameraDistance(fitOptions);
  let desiredDistance = combatDistance;
  for (const forecast of forecasts) {
    if (!forecast) continue;
    const boundaryDistance = fitCombatCameraDistance({ ...fitOptions, players: [p1, p2, forecast.destination] });
    desiredDistance = Math.max(desiredDistance, combatDistance + (boundaryDistance - combatDistance) * forecast.weight);
  }
  const safetyDistance = fitCombatCameraDistance({ ...fitOptions, horizontalInset: 0.94, verticalInset: 0.84 });
  context.cameraZoomState = advanceCameraZoom(reset ? null : context.cameraZoomState,
    desiredDistance, safetyDistance, deltaSeconds);
  const distance = context.cameraZoomState.distance;
  context.cameraTarget.set(lookAtTarget.x, lookAtTarget.y - Math.sin(pitch) * distance, Math.cos(pitch) * distance);
  camera.position.copy(context.cameraTarget);
  const far = Math.max(500, distance + 400);
  if (camera.far !== far) {
    camera.far = far;
    camera.updateProjectionMatrix();
  }
  camera.lookAt(lookAtTarget);
  return camera;
}

const shakeOffset = new THREE.Vector3();
const shakeLookAt = new THREE.Vector3();

/**
 * Rigged fighters' impacts shake the camera, as does `extra` (the well's flash, 0..1). The
 * wobble is a function of game time, not random, so replays and rewinds shake the same way.
 */
function applyImpactShake(context: SceneContext, camera: THREE.Camera, gameTime: number, extra = 0): void {
  const shake = Math.max(extra, getCharacterVisualShake(context.playerVisuals.P1), getCharacterVisualShake(context.playerVisuals.P2));
  if (shake <= 0) return;
  // The perspective camera also moves its aim halfway with the shake.
  // A parallel translation needs only half the travel for the same effect.
  const strength = camera === context.arenaCamera ? 0.5 : 1;
  const amount = shake * shake * (context.cameraZoomState?.distance ?? 0) * IMPACT_SHAKE_SCALE * strength;
  shakeOffset.set(
    Math.sin(gameTime * 71.3) * Math.sin(gameTime * 23.9),
    Math.sin(gameTime * 63.1 + 1.7) * Math.sin(gameTime * 29.3),
    0,
  ).multiplyScalar(amount);
  camera.position.add(shakeOffset);
  if (camera !== context.arenaCamera) camera.lookAt(shakeLookAt.copy(context.lookAtTarget).addScaledVector(shakeOffset, 0.5));
}

export function renderFrame(context: SceneContext, snapshot: RenderSnapshot): void {
  const previousTime = context.lastRenderSnapshot?.gameTime;
  const resetCamera = previousTime === undefined || snapshot.gameTime < previousTime;
  const cameraDelta = resetCamera ? 0 : Math.min(0.1, snapshot.gameTime - previousTime);
  if (context.lastRenderSnapshot && snapshot.gameTime < context.lastRenderSnapshot.gameTime) {
    clearCombatVfxRuntime(context.combatVfxRuntime);
    context.lastRenderSnapshot = null;
  }
  const combatEvents = extractCombatVfxEvents(context.lastRenderSnapshot, snapshot);
  emitCombatVfxEvents(context.combatVfxRuntime, combatEvents, snapshot.gameTime);
  updateCombatVfxRuntime(context.combatVfxRuntime, snapshot.gameTime);
  context.lastRenderSnapshot = snapshot;
  updateStageClock(context, snapshot);

  const camera = updateCamera(context, snapshot, cameraDelta, resetCamera);
  updatePlayerMeshes(context, snapshot);
  // The vortex applies its wrap effect after the sprite scales have been set.
  context.stageVortex?.update(context, snapshot.gameTime, snapshot);
  updatePlayerIndicators(context, snapshot);
  updateProjectileMeshes(context, snapshot);
  updateWormholeBackdrop(context, snapshot);
  const pulseShake = wellPulseFor(context).update(snapshot.wellPulseSeconds, camera);
  applyImpactShake(context, camera, snapshot.gameTime, pulseShake);

  context.renderer.render(context.scene, camera);
}

const wellPulses = new WeakMap<SceneContext, WellPulse>();
/** The flash a fighter leaves as it is lost to the well, made on first use. */
function wellPulseFor(context: SceneContext): WellPulse {
  let pulse = wellPulses.get(context);
  if (!pulse) {
    pulse = createWellPulse(context.scene);
    wellPulses.set(context, pulse);
  }
  return pulse;
}

/** Pitch and distance of the menu camera, which looks down into the well. */
const MENU_CAMERA_PITCH_DEGREES = 14;
const MENU_CAMERA_DISTANCE = 120;
const menuLook = new THREE.Vector3();
const menuThroat = new THREE.Vector3();

/** Places the menu camera looking at menuLook from above and refreshes its matrices. */
function placeMenuCamera(context: SceneContext): void {
  const pitch = THREE.MathUtils.degToRad(MENU_CAMERA_PITCH_DEGREES);
  context.lookAtTarget.copy(menuLook);
  context.cameraTarget.set(menuLook.x, menuLook.y - Math.sin(pitch) * MENU_CAMERA_DISTANCE,
    Math.cos(pitch) * MENU_CAMERA_DISTANCE);
  context.camera.position.copy(context.cameraTarget);
  context.camera.lookAt(context.lookAtTarget);
  context.camera.updateMatrixWorld();
}

/**
 * The title and menus show the stage on its own: no fighters, and the well animating on the
 * wall clock, since the match state is frozen behind the menu. The fighters are hidden for
 * this render only, and the next match frame starts with a fresh camera.
 *
 * `focus` is where the well's throat should sit on screen, in normalised device coordinates
 * (the title puts it under the point of the logo's cone); without one it eases to the centre.
 */
export function renderMenuBackdrop(
  context: SceneContext,
  snapshot: RenderSnapshot,
  timeSeconds: number,
  focus: { x: number; y: number } | null = null,
): void {
  const stage: RenderSnapshot = { ...snapshot, gameTime: timeSeconds };
  updateStageClock(context, stage);
  context.stageVortex?.update(context, timeSeconds, null);
  updateWormholeBackdrop(context, stage);
  context.lastRenderSnapshot = null;

  const far = MENU_CAMERA_DISTANCE + 400;
  if (context.camera.far !== far) {
    context.camera.far = far;
    context.camera.updateProjectionMatrix();
  }
  placeMenuCamera(context);
  if (focus) {
    // Slide the view until the throat projects onto the focus: a couple of linear steps,
    // each scaled by how much world one screen unit spans at the throat's depth.
    for (let step = 0; step < 2; step += 1) {
      menuThroat.copy(fighterLighting.wellPosition).project(context.camera);
      const reach = context.camera.position.distanceTo(fighterLighting.wellPosition)
        * Math.tan(THREE.MathUtils.degToRad(context.camera.fov / 2));
      menuLook.x -= (focus.x - menuThroat.x) * reach * context.camera.aspect;
      menuLook.y -= (focus.y - menuThroat.y) * reach;
      placeMenuCamera(context);
    }
  } else if (menuLook.lengthSq() > 0) {
    menuLook.multiplyScalar(0.9);
    placeMenuCamera(context);
  }

  const hidden: THREE.Object3D[] = [];
  for (const object of [
    context.playerMeshes.P1,
    context.playerMeshes.P2,
    ...Object.values(context.playerIndicators.P1),
    ...Object.values(context.playerIndicators.P2),
    ...context.projectileMeshes.values(),
    // Rigged fighters keep their thrusters and trails in world space beside them, and the
    // round's end can leave the well's flash.
    ...context.scene.children.filter((child) => child.name === 'fighter-fx' || child.name === 'well-pulse'),
  ]) {
    if (object.visible) {
      object.visible = false;
      hidden.push(object);
    }
  }
  context.renderer.render(context.scene, context.camera);
  for (const object of hidden) object.visible = true;
}

/** Everything on the stage that animates with time rather than with the fighters. */
function updateStageClock(context: SceneContext, snapshot: RenderSnapshot): void {
  context.stageBackgroundModel.root.userData.gameTime = snapshot.gameTime;

  context.gravityWell.rotation.z = 0;
  const gravityWellMaterial = context.gravityWell.material;
  if (gravityWellMaterial instanceof THREE.ShaderMaterial) {
    gravityWellMaterial.uniforms.uTime.value = snapshot.gameTime
      * (context.wormholeBackdrop.group.userData.effectSpeed ?? 1);
  }
  context.ring.rotation.z = 0;
  const ringMaterial = context.ring.material as THREE.MeshBasicMaterial;
  const baseRingOpacity = typeof context.ring.userData.baseOpacity === 'number'
    ? context.ring.userData.baseOpacity as number
    : 0.5;
  ringMaterial.opacity = baseRingOpacity * (
    0.78 + Math.abs(Math.sin(snapshot.gameTime * 0.6)) * 0.16
  );
  const starsMaterial = context.stars.material as THREE.PointsMaterial;
  const launchActive = snapshot.players.P1.helpless > 0 || snapshot.players.P2.helpless > 0;
  const baseStarsSize = typeof context.stars.userData.baseSize === 'number'
    ? context.stars.userData.baseSize as number
    : 0.52;
  const baseStarsOpacity = typeof context.stars.userData.baseOpacity === 'number'
    ? context.stars.userData.baseOpacity as number
    : 0.88;
  starsMaterial.size = baseStarsSize * (launchActive ? 1.24 : 1);
  starsMaterial.opacity = Math.min(1, baseStarsOpacity * (launchActive ? 1.08 : 0.96));
}

export function cleanupRender(context: SceneContext): void {
  disposeCombatVfxRuntime(context.combatVfxRuntime);
  context.lastRenderSnapshot = null;

  const playerIds: PlayerId[] = ['P1', 'P2'];
  for (const playerId of playerIds) {
    const visual = context.playerVisuals[playerId];
    context.scene.remove(visual.node);
    disposeCharacterVisualNode(visual.node);
  }

  for (const mesh of context.projectileMeshes.values()) {
    context.scene.remove(mesh);
    disposeProjectileMesh(mesh);
  }
  context.projectileMeshes.clear();

  for (const playerId of playerIds) {
    const indicators = context.playerIndicators[playerId];
    for (const indicator of Object.values(indicators)) {
      context.scene.remove(indicator);
      indicator.traverse((child) => {
        if (!(child instanceof THREE.Mesh)) {
          return;
        }
        child.geometry.dispose();
        if (Array.isArray(child.material)) {
          child.material.forEach((material) => material.dispose());
        } else {
          child.material.dispose();
        }
      });
    }
  }

  context.scene.remove(context.stageBackgroundImage);
  context.stageBackgroundImage.geometry.dispose();
  (context.stageBackgroundImage.material as THREE.Material).dispose();
  disposeImageTextureLibrary(context.imageTextureLibrary);

  disposeStageModelRuntime(context.stageBackgroundModel);

  context.scene.remove(context.wormholeBackdrop.group);
  context.wormholeBackdrop.core.geometry.dispose();
  (context.wormholeBackdrop.core.material as THREE.Material).dispose();
  for (const ring of context.wormholeBackdrop.rings) {
    ring.geometry.dispose();
    (ring.material as THREE.Material).dispose();
  }
  for (const arm of context.wormholeBackdrop.spiralArms) {
    arm.geometry.dispose();
    (arm.material as THREE.Material).dispose();
  }
  context.wormholeBackdrop.particles.geometry.dispose();
  (context.wormholeBackdrop.particles.material as THREE.Material).dispose();

  context.scene.remove(context.stars);
  context.stars.geometry.dispose();
  (context.stars.material as THREE.Material).dispose();

  context.scene.remove(context.arenaBoundary);
  context.arenaBoundary.geometry.dispose();
  (context.arenaBoundary.material as THREE.Material).dispose();

  context.scene.remove(context.arenaMouth);
  context.arenaMouth.geometry.dispose();
  (context.arenaMouth.material as THREE.Material).dispose();

  context.scene.remove(context.arenaRim);
  context.arenaRim.geometry.dispose();
  (context.arenaRim.material as THREE.Material).dispose();

  context.scene.remove(context.arenaLipShelf);
  context.arenaLipShelf.geometry.dispose();
  (context.arenaLipShelf.material as THREE.Material).dispose();

  context.scene.remove(context.arenaLipDepth);
  context.arenaLipDepth.geometry.dispose();
  (context.arenaLipDepth.material as THREE.Material).dispose();

  context.scene.remove(context.arenaDepthTicks);
  context.arenaDepthTicks.geometry.dispose();
  (context.arenaDepthTicks.material as THREE.Material).dispose();

  context.scene.remove(context.gravityWell);
  context.gravityWell.geometry.dispose();
  (context.gravityWell.material as THREE.Material).dispose();

  context.stageVortex?.dispose();
  context.stageVortex = null;

  context.scene.remove(context.ring);
  context.ring.geometry.dispose();
  (context.ring.material as THREE.Material).dispose();
}
