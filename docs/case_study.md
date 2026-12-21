# Paddock: my AI racing driver failed on new tracks. Then I checked the tracks it had trained on.

I wanted a neural network that could drive a race car around a circuit it had never seen, within 5 percent of an optimiser's lap time. To get there I built the whole stack: a simulator, an expert that computes near-optimal laps, a network that learns by copying the expert, a safety layer, and a scoring system designed to be hard to fool.

The network did not reach the goal. On its own it finished none of the four test tracks. The useful part came afterwards. The obvious reading was "it cannot generalise to new tracks". Then it was run on the tracks it had been trained on, and it failed more than half of those too.

**The lesson I took away: before you say a learned driver does not generalise, make it drive its own training tracks.**

![The optimiser's fastest planned lap at Silverstone](figures/silverstone_plan.gif)

*The optimiser's fastest plan at Silverstone, coloured by speed. This is the lap-time benchmark, not the network; the teacher follows a more cautious plan of the same kind.*

## What I built

**A simulator.** A four-wheel GT3-class car with nonlinear tyres, load transfer and aerodynamics, on the layouts of 25 real circuits. The road is flat, and I have not shown that lap times match a real car.

**An expert driver.** An optimiser plans the fastest lap it can find while keeping a set distance from the road's edge (optimal control, solved with CasADi and IPOPT), and a tracking controller (a time-varying LQR) follows that plan. This is the teacher. It does not exist for every circuit: of the 17 real circuits set aside for training, it produced a usable plan for ten, and I trained on eight of them.

**A student.** A small neural network (two hidden layers of 256 units, about 75,000 parameters) that turns 33 local readings into a steering angle and a drive or brake force. It sees only what is near: the car's motion, its position on the road and the curvature ahead. It first copies the teacher. Then it drives by itself while the teacher marks what it should have done, so that it also learns from its own mistakes (behaviour cloning, then DAgger). Besides eight real circuits, it trained on 234 extra tracks, some generated and some built from map data.

**A safety layer.** Up to five times a second it simulates the next five seconds. If the student is heading for trouble and a cautious backup driver could still save the car, the backup takes over.

**A referee.** The simulator, the rules and the track data are locked by checksums, and official scoring runs the driver in a sandbox. A separate review tried 61 ways to cheat the version then in use. Of these, 22 worked, seven of them through gaps I had not known about. The next version fixed five of the findings; the attacks were not rerun against it. To test its tests, 135 bugs were planted one at a time, and all were caught.

## The result that looked simple

A track counts as finished when the car completes two laps without leaving the road or dropping below 5 m/s of forward speed. I trained the network three times.

| Tracks | Network alone | With the safety layer |
|---|---|---|
| 8 real circuits, trained on heavily | 6 of 8 | 7 to 8 of 8 |
| 9 real circuits, never trained on | 0 of 9 | 6 to 8 of 9 |
| 4 validation circuits, never trained on, used to pick the best version | 2 of 4 | 4 of 4 |
| 4 test circuits, scored once | 0 of 4 | not measured |

*Finished tracks per training run. Where one number is given, all three runs scored the same; the test circuits were driven by one run only.*

Read quickly, this says: good on familiar tracks, lost on new ones. The safety layer rescues most of the new ones, but at a price. On the four validation circuits, where I could measure speed, its laps were 27 to 36 percent slower than the benchmark. (The benchmark is the optimiser's fastest plan driven by a tracking controller, or the planned lap itself on the one circuit where that controller failed.)

## The check that changed the story

The eight circuits in the first row had received half of all the training. The other half was spread over the 234 extra tracks, and nobody had checked how the network did on those.

It finished between 32 and 46 percent of them, depending on the training run. Each of them had received about a thirtieth of the training that each of the eight circuits got, though the training data still covered nearly every stretch of a typical one. The teacher, started the same way, finished 223 of the 234.

![Share of tracks finished, by group: the network against the teacher](figures/completion.png)

So "it cannot handle new tracks" was at best half the story. The network had not reliably learned most of the tracks it was taught. The comparison is not perfectly even, because the teacher follows a stored plan for each track that the network never sees, and the extra tracks were kept only if the teacher could finish them. But a gap that large shows up without a single new track.

## What a failure looks like

Both of these are circuits the network trained on heavily.

At Melbourne all three training runs left the road at the same corner, within about five metres of each other. In the run below, the network is up to 5 m/s faster than the teacher in the second half of the braking zone, then slides wide.

![Melbourne: the car runs off the track at the end of a braking zone](figures/failure_melbourne.png)

At Sepang the scoring log says "too slow". The recording says otherwise: the car slides until it is travelling almost sideways, still at about 19 m/s. Only its forward speed, which is what the rule measures, has dropped below the limit.

![Sepang: the car slides until its forward speed drops below the limit](figures/failure_sepang.png)

The surprise is in the bottom panels. The teacher takes each of these corners with one long press of the brake. The network lets go of the brake three times on the way in, for a tenth to a fifth of a second each. At Melbourne it even presses the throttle twice. None of this happens during a gear change.

At Melbourne this is not what the teacher would do: put in the network's exact place there, it would have kept braking hard. At Sepang I cannot say that. The teacher has a rule that goes back to the throttle when the car falls more than a tenth below the planned speed, and the network's first release at Sepang starts while that rule would have been switching on. So part of this may be a habit learned from the teacher and used in the wrong place.

All three training runs do this before the Melbourne corner where they leave the road. It may help explain why the car arrives too fast there, but I cannot call it the cause. The one run that finished Sepang lets go of the brake at the corner shown above on both of its laps, and still gets round. I have not tested why the network does this, or whether the teacher could have saved the car from there. But no count of finished tracks would have shown it.

## Three suspects, no conviction

I tested three explanations. For each one, what would count as a yes was written down before the run.

1. **A timing mismatch.** A read-through of the training code showed that the network was trained to hold each command for a tenth of a second but was scored while updating five times as often. That is a real flaw. Matching the two, in either direction, did not bring the network to the goal.
2. **Copying its last move.** Networks like this can learn to repeat their previous command instead of reading the road. Removing the previous steering command from the input made no clear difference, though this is a weak test: the network can still work that command out from the car's motion.
3. **Simply not being taught.** I added two of the nine circuits it had never trained on to the training. One was then finished in all three runs and the other in one of three. That is better than zero, but short of the bar set beforehand.

One pattern did show up: the tighter a track's tightest corner, the less often it was finished. The nine circuits it never trained on have the tightest corners of any group I measured, and seven of them never had a usable teacher plan, so for them I cannot separate "new" from "hard". That tells me where to look, not why it fails.

## What I would check first next time

I do not know the cause. These are gaps in my setup that I have confirmed in the code and data. None is proven to be the reason, and they are in the order I would work through them.

1. **One track first.** I never tested whether the network could master a single circuit on its own. That is the cheapest test there is, and it should have come before 242 tracks.
2. **Look at the driving, not just the score.** I ran study after study on finish counts before I plotted a single failure of this network. The two recordings above showed a braking fault that no score had hinted at. The next step is to hand the wheel to the teacher at different points before a crash, to find where the car is already lost, and to retrain without the teacher's catch-up rule to see whether the brake releases go away.
3. **Give partial credit.** Finished or not finished treats a crash in the first corner like a crash near the end. Distance covered was recorded all along; I should have used it.
4. **Show the network the road's edges ahead.** It sees the curvature at 13 points ahead, but the road's width at only one, 40 metres away.
5. **Use one teacher.** On real circuits the teacher stayed two metres from the edge, on the extra tracks only one. The network was never told which rule applied.
6. **Balance the training signal.** Steering and throttle errors were added up without weights, though the throttle and brake signal varies about two and a half times as much in the data I sampled.

## How far to trust this

- Only this network's test score went through the sandboxed referee. Its other results come from running the same simulator and rules directly, and I did not check the two routes against each other.
- The four test circuits were not untouched: an earlier version of the network had been scored on them many times. With the safety layer, that version finished all four, 19 to 21 percent slower than the benchmark.
- The best version was chosen on the four validation circuits, so results there are flattering.
- The test score comes from one training run.
- Everything here happens in my own simulator. It says nothing yet about a real car.

Code, reports and the source of every number are in the [repository](../README.md).
