import * as THREE from 'three';
import type { PlayerId, PlayerRenderSnapshot } from '../../sim/types';
import type { CharacterId } from '../../sim/characters';
import { CHARACTER_BY_ID } from '../../sim/characters';
import { FighterAim, type OrbitView } from './aim';
import { CLIP_SEGMENTS, VANGUARD_SEGMENTS, advanceClipMemory, createClipMemory, moveLayers, phaseTimingsFromMoves, type ClipFrame, type ClipSegments, type PhaseTimings } from './clipMapping';
import { FIGHTER_CENTRE_HEIGHT, FIGHTER_SIDE_TURN, FighterRig, loadFighterAsset, type FighterAsset } from './fighterRig';
import { dunkDrive, dunkedClimb, dunkedDepth, dunkedFall, dunkedTiltWeight, DUNK_RECOIL_END } from './dunkMotion';
import { fighterView, fighterWell } from './lighting';
import { detectOutcomes, type FighterOutcome, type OutcomeFrame } from './outcomes';
import { resolveFighterPalette, type FighterPalette } from './palettes';
import { usesOrbitOrientation } from './preferences';
import { MotionSway, WALK_SPEED } from './sway';
import { WallSkim, createWallContact, findWallContact } from './wallSkim';

// Match runtime for one rigged fighter, driven purely by render snapshots so rollback
// rewinds and replay review land on the same pose. Loaded lazily by characterVisual.ts.

/** Seconds to stagger P2's idle so a mirror match doesn't move in lockstep. */
const P2_IDLE_OFFSET = 0.13;
/** Idle drift through attacks and hits, as a share of the full drift (fighterRig.ts setDrift). */
const DRIFT_IN_MOVES = 0.3;
const P2_DRIFT_OFFSET_SECONDS = 3.7;
/**
 * Presentation hit-stop per outcome, in seconds: both fighters' poses hold and sparks slow
 * for a beat so the hit lands. The simulation never pauses.
 */
const HIT_STOP: Partial<Record<FighterOutcome, number>> = {
  launch_hit: 0.09, launched: 0.09, clash: 0.07, dunk_hit: 0.12, dunked: 0.12,
  parried: 0.08, got_parried: 0.08, launch_break: 0.05, round_won: 0.32, round_lost: 0.32,
};
/** Sparks run at this share of speed during hit-stop. */
const HIT_STOP_TIME_SCALE = 0.2;
/** Seconds to blend from a held pose back into the live animation. */
const THAW_SECONDS = 0.10;
// One world scale for the entire match, including launches, passes and
// recoverable dunks. The outer node owns the final KO shrink.
const FIGHTER_WORLD_SCALE = 1.9;
/** Faster than this between frames is a wrap or a rewind, not movement. */
const MAX_PLAUSIBLE_SPEED = 220;
/**
 * Dunks (see dunkMotion.ts): how deep the dunked fighter is driven into the well (world
 * units, and never past most of the way to the stage's surface); how far it turns from
 * side-on toward the camera (enough to put its back to the well while the jackknife still
 * reads in profile), tips back toward its fall and snaps its head back; and how far the
 * dunker leans into the screen.
 */
const DUNK_DEPTH = 44;
const DUNK_DEPTH_SHARE = 0.8;
const DUNKED_TURN = 0.55;
const DUNKED_TILT = THREE.MathUtils.degToRad(35);
const DUNKED_SPIN = THREE.MathUtils.degToRad(45);
const DUNK_DRIVE_TILT = THREE.MathUtils.degToRad(30);
/** Lost to the well (wellFall): extra depth below the funnel, turns of tumble and tip. */
const LOST_PLUNGE = 70;
const LOST_SPIN = THREE.MathUtils.degToRad(540);
const LOST_TILT = THREE.MathUtils.degToRad(40);
/** The authored movement loops carry the heading; the procedural sway adds this much give. */
const SWAY_SHARE = 0.5;
/**
 * The Abyssal Reel's line (fighterFx.ts setReelLine): it shoots out to the Reel's full range
 * over this long on the active frames, and snaps back over this long as the arms reel in.
 * A catch holds both fighters a beat.
 */
const REEL_SHOOT_SECONDS = 0.07;
const REEL_SNAP_SECONDS = 0.14;
const REEL_CATCH_HIT_STOP = 0.06;
/**
 * The Void Step (updateVoidStep): the smear from where the Seer vanished to where it will
 * arrive builds over the void and fades over this long after it arrives.
 */
const VOID_SMEAR_FADE_SECONDS = 0.18;
/**
 * The wall skim (wallSkim.ts): how thick the body counts round its anchors when testing
 * them against the well's wall, in world units at the closest camera (it grows with the
 * view scale), so armour and limbs meet the wall about where the model does.
 */
const WALL_SKIN = 0.3;

export interface RiggedFighterRuntime {
  readonly node: THREE.Object3D;
  /** Camera shake this fighter's impacts ask for, 0..1. */
  readonly shake: number;
  update(outer: THREE.Object3D, own: PlayerRenderSnapshot, opponent: PlayerRenderSnapshot, gameTime: number, winner: PlayerId | null): void;
  dispose(): void;
}

function outcomeFields(player: PlayerRenderSnapshot): OutcomeFrame['own'] {
  const { launchFlash, breakFlash, helpless, recovering, parry, presentationAction } = player;
  return { launchFlash, breakFlash, helpless, recovering, parry, presentationAction };
}

export async function createRiggedFighter(characterId: CharacterId, playerId: PlayerId, paletteIndex: number): Promise<RiggedFighterRuntime> {
  const asset = await loadFighterAsset(characterId);
  return new MatchFighter(asset, characterId, playerId, resolveFighterPalette(characterId, paletteIndex));
}

class MatchFighter implements RiggedFighterRuntime {
  private readonly rig: FighterRig;
  private readonly timings: PhaseTimings;
  private readonly segments: ClipSegments;
  private readonly memory: ReturnType<typeof createClipMemory>;
  private readonly viewPosition = new THREE.Vector3();
  private readonly glowColour: THREE.Color;
  private readonly aim: FighterAim;
  private readonly sway = new MotionSway();
  private lastGameTime: number | null = null;
  private profileTilt = 0;
  private fallFacing = 1;
  private overPass = false;
  private passHeight = 0;
  private previous: OutcomeFrame | null = null;
  /** Hit-stop: the pose held until `until`, then thawed back into the live clip. */
  private hold: { until: number; frame: ClipFrame } | null = null;
  private thaw: { from: ClipFrame; start: number } | null = null;
  private readonly lastPosition = new THREE.Vector2();
  private hasLastPosition = false;
  private readonly velocity = new THREE.Vector2();
  private readonly ownCentre = new THREE.Vector3();
  private readonly opponentCentre = new THREE.Vector3();
  private readonly tiltAxis = new THREE.Vector3();
  private readonly tilt = new THREE.Vector3();
  /** The Reel's range, for its line; its last end and when it ended, for the snap back. */
  private readonly reelRange: number;
  private reelSnap: { end: THREE.Vector3; at: number } | null = null;
  private reelCaught = false;
  private reeled = false;
  /** The Void Step: last frame's phase, where it vanished, and when it arrived. */
  private voidPhase: 'tell' | 'void' | 'arrive' | null = null;
  private readonly voidFrom = new THREE.Vector3();
  private readonly lastCentre = { at: new THREE.Vector3(), valid: false };
  private voidArrivedAt: number | null = null;
  private readonly effectColour: THREE.Color;
  private readonly wallSkim = new WallSkim();
  private readonly wallContact = createWallContact();

  constructor(asset: FighterAsset, private readonly characterId: CharacterId, private readonly playerId: PlayerId, palette: FighterPalette) {
    this.rig = new FighterRig(asset, palette);
    this.rig.setViewScale(FIGHTER_WORLD_SCALE);
    this.timings = phaseTimingsFromMoves(CHARACTER_BY_ID[characterId].moves);
    this.reelRange = CHARACTER_BY_ID[characterId].moves.special.size.range;
    this.segments = CLIP_SEGMENTS[characterId] ?? VANGUARD_SEGMENTS;
    this.memory = createClipMemory(playerId === 'P2' ? P2_IDLE_OFFSET : 0);
    this.aim = new FighterAim(playerId === 'P1' ? 1 : -1);
    this.glowColour = new THREE.Color(palette.energy);
    this.effectColour = new THREE.Color(palette.effect ?? palette.trim);
  }

  get node(): THREE.Object3D {
    return this.rig.root;
  }

  get shake(): number {
    return this.rig.fx.shake;
  }

  update(outer: THREE.Object3D, own: PlayerRenderSnapshot, opponent: PlayerRenderSnapshot, gameTime: number, winner: PlayerId | null): void {
    // Effects live in world space beside the fighter, not under its moving node.
    const world = outer.parent;
    if (world && this.rig.fx.group.parent !== world) world.add(this.rig.fx.group);
    const jumped = this.lastGameTime === null || gameTime < this.lastGameTime || gameTime - this.lastGameTime > 0.25;
    const dt = jumped ? 0 : gameTime - this.lastGameTime!;
    this.lastGameTime = gameTime;
    const lastFrame = this.memory.current;
    const blend = advanceClipMemory(this.memory, own, gameTime, this.timings, this.segments);
    const snap = jumped || blend.reset;
    if (blend.reset) this.rig.fx.reset();
    if (snap) {
      this.previous = null;
      this.hold = null;
      this.thaw = null;
      this.hasLastPosition = false;
      this.velocity.set(0, 0);
      this.reelSnap = null;
      this.reelCaught = false;
      this.reeled = false;
      this.wallSkim.reset();
      this.voidPhase = null;
      this.voidArrivedAt = null;
      this.lastCentre.valid = false;
    }
    this.trackVelocity(own, dt);
    const current: OutcomeFrame = { own: outcomeFields(own), opponent: outcomeFields(opponent), winner };
    const outcomes = this.previous ? detectOutcomes(this.playerId, this.previous, current) : [];
    // A hit can skip the rest of the active frames and put the simulation
    // directly in recovery. Hold the strike on contact before lowering it.
    const strike = outcomes.includes('dunk_hit') ? this.segments.dunk : outcomes.includes('launch_hit') ? this.segments.launch : null;
    if (strike && own.presentationAction === 'attack_recovery' && blend.current.clip === strike.clip) {
      const frame = lastFrame?.clip === strike.clip ? lastFrame.frame : strike.active[0];
      blend.current = { clip: strike.clip, frame: THREE.MathUtils.clamp(frame, ...strike.active) };
    }
    // Moving under its own power, the body leans and sways into the movement and the
    // thrusters fire; otherwise the clip owns the body.
    const free = own.presentationAction === 'idle' || own.presentationAction === 'boost';
    const { aim, rig, sway, velocity } = this;
    sway.update(velocity.x, velocity.y, free, dt, snap);
    // Face the opponent wherever they are; attacks aim the lance's thrust at them.
    // A raised Bastion holds the way it faced as it rose, so an opponent can be seen to get round it.
    // Guard direction is a unit vector. Give it enough length to clear the
    // same aim dead zone as a fighter standing on the guarded side.
    const aimX = own.guardDir ? own.guardDir.x * 10 : opponent.pos.x - own.pos.x;
    const aimY = own.guardDir ? own.guardDir.y * 10 : opponent.pos.y - own.pos.y;
    // Orbit turns the body in depth toward the opponent rather than rolling it flat.
    // The Seer folds nearly horizontal in a dash and before Void Step.
    // Seen head-on, her torso hides her legs. Keep the glide in profile.
    const gliding = this.characterId === 'void_seer' && (free || own.voidStep !== undefined);
    const orbit: OrbitView | null = usesOrbitOrientation()
      ? { elevation: rig.orbitElevation, pitch: fighterView.pitch, sideTurn: FIGHTER_SIDE_TURN,
        frontLimit: THREE.MathUtils.degToRad(gliding ? 6 : 12), backLimit: THREE.MathUtils.degToRad(42) }
      : null;
    // Back out of a Void Step, it is already turned to the target it passed through.
    const turnAtOnce = snap || (own.voidStep !== undefined && own.voidStep.phase !== 'tell' && this.voidPhase !== 'arrive');
    // Recovery samples the same action clip as the strike. Release its aim
    // once it has landed, even when the target wraps to the opposite edge.
    const recovering = own.presentationAction === 'attack_recovery';
    // Keep the weapon on its contact line through hit-stop. A launched
    // opponent can cross behind us before the animation resumes.
    const holdAim = !turnAtOnce && (strike !== null || (recovering && this.hold && gameTime < this.hold.until));
    const recovery = own.recovering > 0 ? own.recoveryProgress : 0;
    // The Duelist's paired wings flare toward the camera on impact. Preserve
    // the incoming angle in flight and let that clip take over at contact.
    const pairedWings = this.characterId === 'duelist';
    // The Seer unfolds from a head-down tumble before turning through the camera.
    const returning = this.characterId === 'void_seer' && blend.previous?.clip === this.segments.helpless.clip
      && blend.current.clip === this.segments.idle.clip;
    const tumbling = own.helpless > 0 || returning || (!pairedWings && own.recovering > 0 && recovery < DUNK_RECOIL_END);
    if (!holdAim && orbit && tumbling && !turnAtOnce) {
      // Let the launch clip carry the tumble across the seam. Finish an existing
      // turn toward profile without spinning to face a target now on the other side.
      aim.updateOrbit(pairedWings ? 0 : aim.facing * 10, 0, undefined, false, dt, orbit);
    } else if (!holdAim) {
      if (orbit) aim.updateOrbit(aimX, aimY, recovering ? undefined : rig.thrustDirection(blend.current.clip), turnAtOnce, dt, orbit, sway.intent.x, sway.intent.y);
      else aim.update(aimX, aimY, rig.thrustAngle(blend.current.clip), turnAtOnce, dt, sway.intent.x, sway.intent.y);
    }
    const shown = aim.shown;
    // Dunked: driven down into the well back first, turned to the camera, tipped toward
    // its fall and spinning over backward, then righting itself to climb back out.
    // Lost to the well at the end of a round (roundCeremony.ts): fully turned and tipped,
    // tumbling faster as it drops down the funnel past the surface to the throat.
    const lost = own.wellFall ?? 0;
    const fall = Math.max(dunkedFall(recovery), Math.min(1, lost * 3));
    const surface = fighterWell.surfaceDepth(Math.hypot(own.pos.x, own.pos.y));
    const plunge = Math.min(DUNK_DEPTH, DUNK_DEPTH_SHARE * surface);
    // At point blank the two 3D bodies can occupy the same space. The
    // fighter entering from above clears the other in depth, keeping that
    // lane until they part. Leave the two arena positions untouched.
    const gap = Math.hypot(own.pos.x - opponent.pos.x, own.pos.y - opponent.pos.y);
    if (gap >= 9 || snap) {
      this.overPass = own.pos.y > opponent.pos.y || (own.pos.y === opponent.pos.y && this.playerId === 'P1');
    }
    const lift = orbit && this.overPass && !own.recovering && !opponent.recovering && !lost && !opponent.wellFall
      ? 2.7 * (1 - THREE.MathUtils.smoothstep(gap, 1, 9)) : 0;
    this.passHeight = snap ? lift : this.passHeight + THREE.MathUtils.clamp(lift - this.passHeight, -28 * dt, 28 * dt);
    const finalFall = own.wellFall !== undefined;
    rig.root.position.z = finalFall
      ? -(surface * Math.min(1, lost * 1.6) + LOST_PLUNGE * lost * lost)
      : this.passHeight - plunge * dunkedDepth(recovery);
    // In Orbit the dunked fighter turns out of its depth turn too, back to the well.
    // Scale the destination of the turn, not its path through the back.
    // Otherwise ending a crossover during a fall drops a half-turn in one frame.
    const tip = orbit && !finalFall && !pairedWings ? fall * dunkedTiltWeight(recovery) : fall;
    rig.setOrbit(orbit && { pitch: orbit.pitch, yaw: shown.orbit * (1 - fall) - FIGHTER_SIDE_TURN * DUNKED_TURN * tip, through: shown.through });
    rig.setFacing(shown.facing, orbit ? 'turn' : 'mirror', orbit ? shown.yaw : shown.yaw * (1 - DUNKED_TURN * fall));
    rig.setTurnLag(orbit && aim.turnProgress < 1
      ? (shown.through ? -1 : 1) * aim.facing * Math.sin(Math.PI * aim.turnProgress) : 0);
    if (!fall || snap) this.fallFacing = shown.facing;
    rig.setRoll(shown.roll + this.fallFacing * (DUNKED_SPIN * fall + LOST_SPIN * lost * lost));
    rig.setHeadTurn(shown.headTurn * (1 - fall));
    const travel = velocity.lengthSq() > 1 ? velocity.clone().normalize() : new THREE.Vector2(-own.pos.x, -own.pos.y).normalize();
    if (fall > 0) {
      // Rotating the back (away from the camera) toward the travel tips it into the fall.
      this.tiltAxis.set(travel.y, -travel.x, 0).multiplyScalar(DUNKED_TILT * tip + LOST_TILT * lost);
    } else {
      // The dunker leans its strike down into the well: the thrust toward the opponent
      // turns into the screen.
      const lean = dunkDrive(this.hold?.frame ?? blend.current, this.segments);
      const toward = new THREE.Vector2(opponent.pos.x - own.pos.x, opponent.pos.y - own.pos.y);
      if (toward.lengthSq() > 1e-6) toward.normalize();
      this.tiltAxis.set(-toward.y, toward.x, 0).multiplyScalar(DUNK_DRIVE_TILT * lean);
    }
    // When a target passes through the dunker, the tilt axis reverses.
    // Ease the lean through zero instead of snapping across the full arc.
    if (turnAtOnce) this.tilt.copy(this.tiltAxis);
    else if (!holdAim) this.tilt.add(this.tiltAxis.sub(this.tilt).clampLength(0, 3 * Math.PI * dt));
    rig.setTilt(this.tiltAxis.copy(this.tilt).normalize(), this.tilt.length());
    // Movement in the body's frame picks the directional loops (forward, back, up, down).
    const { intent } = sway;
    const along = (intent.x * rig.forward.x + intent.y * rig.forward.y) * shown.steady;
    const rise = (intent.x * rig.up.x + intent.y * rig.up.y) * shown.steady;
    // A fighter that wakes on "Engage" (the Bell) glides in on its rest pose: the movement
    // loops would open its lids during the arrival.
    const asleep = own.atRest === true && this.segments.wake !== undefined;
    rig.setMoveLayers(asleep ? [] : moveLayers(this.segments, along, rise, own.boostActive || own.superBoost > 0, gameTime, this.memory.seatOffset));
    rig.setSway(along * SWAY_SHARE, rise * SWAY_SHARE);
    // Idle life: full while hovering or moving under its own power, a trace through moves
    // and hits so the authored poses keep their shape. P2 runs on an offset clock so the
    // two never breathe in step.
    rig.setDrift(free ? 1 : DRIFT_IN_MOVES, gameTime + (this.playerId === 'P2' ? P2_DRIFT_OFFSET_SECONDS : 0));
    // Keep authored wind-ups and strikes on time, even for the quickest
    // launch. Limit joint speed only on the way back and between actions.
    const attacking = own.presentationAction === 'launch' || own.presentationAction === 'dunk' || strike !== null;
    if (attacking) this.thaw = null;
    const displayed = this.poseWithHitStop(blend, gameTime, turnAtOnce || attacking ? undefined : dt);
    // Keep the contact line through hit-stop and leave deliberate falls alone.
    const canTilt = free || recovering || own.voidStep !== undefined || own.presentationAction === 'parry';
    if (orbit && canTilt && !attacking && !holdAim && !tumbling && !fall) {
      // Blend with the recovering pose. Applying the full tilt as the hold
      // releases can swing the lance across the entire fighter in one frame.
      const start = this.thaw?.start ?? this.memory.stateStartedAt;
      const share = recovering && !turnAtOnce ? THREE.MathUtils.smoothstep(gameTime - start, 0, THAW_SECONDS) : 1;
      this.profileTilt = rig.limitForeshortening(this.profileTilt, share, turnAtOnce ? undefined : dt);
    } else {
      this.profileTilt = 0;
    }
    const { drive } = rig.fx;
    // Gone into the throat: its glows and trails go with it.
    rig.fx.setVisible(lost < 1);
    drive.lift = dunkedClimb(recovery);
    // Climbing out of the well, the thrusters fire from the feet, down into it.
    if (drive.lift > 0) drive.direction.set(rig.up.x * 0.6, rig.up.y * 0.6, 0.8);
    else drive.direction.set(velocity.x, velocity.y, 0);
    drive.move = free ? Math.min(1, velocity.length() / WALK_SPEED) : 0;
    drive.boost = own.boostActive;
    drive.superBoost = own.superBoost > 0;
    rig.fx.boostScale = own.superBoost > 0 ? 1.7 : 1;
    // Outcome effects fire after posing, so they sit on the live lance and body.
    for (const outcome of outcomes) {
      rig.centre(this.ownCentre);
      this.opponentCentre.set(opponent.pos.x, opponent.pos.y + FIGHTER_CENTRE_HEIGHT, this.ownCentre.z);
      rig.fx.outcome(outcome, this.ownCentre, this.opponentCentre);
      const stop = HIT_STOP[outcome] ?? 0;
      if (stop > 0) this.hold = { until: Math.max(this.hold?.until ?? 0, gameTime + stop), frame: displayed };
    }
    this.previous = current;
    this.updateReel(own, opponent, gameTime, displayed);
    this.updateVoidStep(own, gameTime, dt, snap);
    this.updateWallSkim(dt);

    // The match camera looks down -Z from in front of the arena; aim view-facing effects there.
    this.viewPosition.set(own.pos.x, own.pos.y - 12, 60);
    rig.fx.bastionActive = !!own.guardDir;
    rig.updateEffects(this.hold ? dt * HIT_STOP_TIME_SCALE : dt, this.hold?.frame ?? blend.current, this.viewPosition, this.glowColour);
  }

  /**
   * The Abyssal Reel, read from the snapshots: on its active frames the arms' line shoots
   * out from the club along the aim, or holds onto the catch and hauls it in; then it snaps
   * back as the arms reel in. A catch flashes where it bit; the fighter caught is held exposed.
   */
  private updateReel(own: PlayerRenderSnapshot, opponent: PlayerRenderSnapshot, gameTime: number, pose: ClipFrame): void {
    const { fx } = this.rig;
    const centre = this.rig.centre(this.ownCentre);
    const reel = own.reel;
    if (reel && own.presentationAction === 'special' && own.presentationPhase === 'active') {
      const end = reel.caught
        ? new THREE.Vector3(opponent.pos.x, opponent.pos.y + FIGHTER_CENTRE_HEIGHT, centre.z)
        : new THREE.Vector3(reel.dir.x, reel.dir.y, 0)
          .multiplyScalar(this.reelRange * Math.min(1, (own.presentationElapsedSeconds ?? 0) / REEL_SHOOT_SECONDS))
          .add(centre);
      fx.setReelLine(end, 1, reel.caught);
      if (reel.caught && !this.reelCaught) {
        fx.reelCatch(end);
        this.hold = { until: Math.max(this.hold?.until ?? 0, gameTime + REEL_CATCH_HIT_STOP), frame: this.hold?.frame ?? pose };
      }
      this.reelCaught = reel.caught;
      this.reelSnap = { end, at: gameTime };
    } else if (this.reelSnap && gameTime >= this.reelSnap.at && gameTime - this.reelSnap.at < REEL_SNAP_SECONDS) {
      const t = (gameTime - this.reelSnap.at) / REEL_SNAP_SECONDS;
      fx.setReelLine(this.reelSnap.end.clone().lerp(centre, t), 1 - t, this.reelCaught);
    } else {
      fx.setReelLine(null);
      this.reelSnap = null;
      this.reelCaught = false;
    }
    const reeled = opponent.reel?.caught === true;
    if (reeled && !this.reeled) {
      fx.reeled();
      this.hold = { until: Math.max(this.hold?.until ?? 0, gameTime + REEL_CATCH_HIT_STOP), frame: this.hold?.frame ?? pose };
    }
    this.reeled = reeled;
  }

  /**
   * The Void Step, read from the snapshots. In the void the simulation already holds the
   * Seer where it will arrive, so the body hides, an afterimage holds the last pose seen
   * where it vanished, and a smear runs from there to the arrival; it reappears with a flash.
   */
  private updateVoidStep(own: PlayerRenderSnapshot, gameTime: number, dt: number, snap: boolean): void {
    const { rig } = this;
    const { fx } = rig;
    const phase = own.voidStep?.phase ?? null;
    const gone = phase === 'void';
    const centre = rig.centre(this.ownCentre);
    if (gone && this.voidPhase !== 'void' && !snap) {
      rig.leaveAfterimage(this.effectColour);
      this.voidFrom.copy(this.lastCentre.valid ? this.lastCentre.at : centre);
      fx.voidVanish(this.voidFrom, centre.clone().sub(this.voidFrom).normalize());
    } else if (gone && snap) {
      this.voidFrom.copy(centre);
    }
    if (!gone && this.voidPhase === 'void' && !snap) {
      const along = centre.clone().sub(this.voidFrom);
      fx.voidArrive(centre, along.lengthSq() > 1e-6 ? along.normalize() : rig.forward.clone());
      this.voidArrivedAt = gameTime;
    }
    rig.setCloaked(gone);
    rig.updateAfterimage(dt, snap);
    if (gone) {
      fx.setVoidSmear(this.voidFrom, centre, 1);
    } else if (this.voidArrivedAt !== null && gameTime - this.voidArrivedAt < VOID_SMEAR_FADE_SECONDS) {
      fx.setVoidSmear(this.voidFrom, centre, 1 - (gameTime - this.voidArrivedAt) / VOID_SMEAR_FADE_SECONDS);
    } else {
      fx.setVoidSmear(null, null);
      this.voidArrivedAt = null;
    }
    this.voidPhase = phase;
    if (!gone) {
      this.lastCentre.at.copy(centre);
      this.lastCentre.valid = true;
    }
  }

  /**
   * The wall skim: driven down into the well (dunked, or lost at the round's end), the posed
   * body is tested against the funnel's wall, and where it meets it the effects scrape.
   */
  private updateWallSkim(dt: number): void {
    const { fx, root } = this.rig;
    const centre = this.rig.centre(this.ownCentre);
    const plunged = fighterWell.wall && root.position.z < 0;
    const contact = plunged
      ? findWallContact(centre, fx.bodyPoints(), fighterWell.surfaceDepth, WALL_SKIN * fx.viewScale, this.wallContact)
      : null;
    fx.setWallSkim(this.wallSkim.update(dt, centre, contact, fighterWell.surfaceDepth));
  }

  /** Smoothed velocity from position changes, ignoring wraps and rewinds. */
  private trackVelocity(own: PlayerRenderSnapshot, dt: number): void {
    if (this.hasLastPosition && dt > 0) {
      const vx = (own.pos.x - this.lastPosition.x) / dt;
      const vy = (own.pos.y - this.lastPosition.y) / dt;
      if (Math.hypot(vx, vy) < MAX_PLAUSIBLE_SPEED) {
        const blend = 1 - Math.exp(-12 * dt);
        this.velocity.x += (vx - this.velocity.x) * blend;
        this.velocity.y += (vy - this.velocity.y) * blend;
      }
    }
    this.lastPosition.set(own.pos.x, own.pos.y);
    this.hasLastPosition = true;
  }

  /** Pose the live clip and return the dominant frame for a new hit-stop.
   * On the first tick of a break or fall the incoming clip has zero weight. */
  private poseWithHitStop(blend: ReturnType<typeof advanceClipMemory>, gameTime: number, dt?: number): ClipFrame {
    if (this.hold && gameTime >= this.hold.until) {
      this.thaw = { from: this.hold.frame, start: gameTime };
      this.hold = null;
    }
    if (this.hold) {
      this.rig.pose(this.hold.frame, null, 1, 0);
      return this.hold.frame;
    }
    if (this.thaw && gameTime - this.thaw.start >= THAW_SECONDS) this.thaw = null;
    const from = this.thaw?.from ?? blend.previous;
    const weight = this.thaw ? (gameTime - this.thaw.start) / THAW_SECONDS : blend.weight;
    this.rig.pose(blend.current, from, weight, dt);
    return from && weight < 0.5 ? from : blend.current;
  }

  dispose(): void {
    this.rig.dispose();
  }
}
