import * as THREE from 'three';
import type { PlayerId, PlayerRenderSnapshot } from '../../sim/types';
import type { CharacterId } from '../../sim/characters';
import { CHARACTER_BY_ID } from '../../sim/characters';
import { FighterAim } from './aim';
import { advanceClipMemory, createClipMemory, phaseTimingsFromMoves, type PhaseTimings } from './clipMapping';
import { FighterRig, loadFighterAsset, type FighterAsset } from './fighterRig';
import { resolveFighterPalette, type FighterPalette } from './palettes';

// Match runtime for one rigged fighter, driven purely by render snapshots so rollback
// rewinds and replay review land on the same pose. Loaded lazily by characterVisual.ts.

/** Seconds to stagger P2's idle so a mirror match doesn't move in lockstep. */
const P2_IDLE_OFFSET = 0.13;

export interface RiggedFighterRuntime {
  readonly node: THREE.Object3D;
  update(outer: THREE.Object3D, own: PlayerRenderSnapshot, opponent: PlayerRenderSnapshot, gameTime: number): void;
  dispose(): void;
}

export async function createRiggedFighter(characterId: CharacterId, playerId: PlayerId, paletteIndex: number): Promise<RiggedFighterRuntime> {
  const asset = await loadFighterAsset(characterId);
  return new MatchFighter(asset, characterId, playerId, resolveFighterPalette(paletteIndex));
}

class MatchFighter implements RiggedFighterRuntime {
  private readonly rig: FighterRig;
  private readonly timings: PhaseTimings;
  private readonly memory: ReturnType<typeof createClipMemory>;
  private readonly viewPosition = new THREE.Vector3();
  private readonly glowColour: THREE.Color;
  private readonly aim: FighterAim;
  private lastGameTime: number | null = null;

  constructor(asset: FighterAsset, characterId: CharacterId, playerId: PlayerId, palette: FighterPalette) {
    this.rig = new FighterRig(asset, palette);
    this.timings = phaseTimingsFromMoves(CHARACTER_BY_ID[characterId].moves);
    this.memory = createClipMemory(playerId === 'P2' ? P2_IDLE_OFFSET : 0);
    this.aim = new FighterAim(playerId === 'P1' ? 1 : -1);
    this.glowColour = new THREE.Color(palette.energy);
  }

  get node(): THREE.Object3D {
    return this.rig.root;
  }

  update(outer: THREE.Object3D, own: PlayerRenderSnapshot, opponent: PlayerRenderSnapshot, gameTime: number): void {
    // Effects live in world space beside the fighter, not under its moving node.
    const world = outer.parent;
    if (world && this.rig.fx.group.parent !== world) world.add(this.rig.fx.group);
    const jumped = this.lastGameTime === null || gameTime < this.lastGameTime || gameTime - this.lastGameTime > 0.25;
    const dt = jumped ? 0 : gameTime - this.lastGameTime!;
    this.lastGameTime = gameTime;
    const blend = advanceClipMemory(this.memory, own, gameTime, this.timings);
    if (blend.reset) this.rig.fx.reset();
    // Face the opponent wherever they are; attacks aim the lance's thrust at them.
    const { aim, rig } = this;
    aim.update(opponent.pos.x - own.pos.x, opponent.pos.y - own.pos.y, rig.thrustAngle(blend.current.clip), jumped || blend.reset, dt);
    rig.setFacing(aim.facing);
    rig.setRoll(aim.roll);
    rig.setHeadTurn(aim.headTurn);
    rig.pose(blend.current, blend.previous, blend.weight);
    rig.fx.boostScale = own.superBoost > 0 ? 1.7 : 1;
    // The match camera looks down -Z from in front of the arena; aim view-facing effects there.
    this.viewPosition.set(own.pos.x, own.pos.y - 12, 60);
    rig.updateEffects(dt, blend.current, this.viewPosition, this.glowColour);
  }

  dispose(): void {
    this.rig.dispose();
  }
}
