# Readout Pipeline Queueing Simulation

Configurable discrete-event simulation of a qubit processing pipeline for readout data with finite buffers and backpressure, used to find the bottleneck stage and the maximum sustainable arrival rate.

## Overview

**Motivation.** In a fault-tolerant quantum computer, syndrome and readout data must be processed in real time. If the classical processing pipeline cannot keep pace with the arrival rate, a backlog builds and latency grows.

 This project models a simplified multistage pipeline to find its maximum sustainable rate and its bottleneck. It is a simplified model, not a model of a specific hardware system.

The simulation analyses:

- **Throughput:** the number of readout messages processed per microsecond.
- **Latency:** the time taken for a message to travel through the system and produce an output from Stage C.
- **Component utilisation:** the proportion of time each component spends processing messages.
- **Queue dynamics:** how queue lengths and component blocking change with the input arrival rate.

The model is implemented in Python using a discrete-event simulation. Multiple runs are performed for each input parameter to estimate average performance and variability.

## System
There are two main objects in the simulation

- `Source` - Models a source of information. Qubits read and entering the processing pipeline
- `Component` - Device forming part of the processing pipeline. The internal workings of these devices are abstracted away, and we model only the time taken to process qubits. Each device can process a single qubit at once. Devices that can process multiple qubits in parallel can be modelled by placing two components in parallel. The time it takes the component to process a qubit comes from a configurable distribution.

## Method

### Discrete-event simulation

The simulation advances time directly between events rather than using a fixed timestep. The main events are:

- Message arrivals into the queue for Stage A.
- Processing completions at all latter stages.

Arrivals are modelled as a Poisson process with exponentially distributed inter-arrival times. The parameter $\tau$ is the mean time between qubit arrival time, in microseconds, so the mean arrival rate is $1/\tau$ messages per microsecond.

Each component processes one message at a time, with processing times sampled from the distributions defined in the sim config.

Queues are represented by their lengths rather than by storing individual messages. This is sufficient for analysing aggregate system performance.

Experiments are perfomed in parallel to provide large speedups.

### Blocking and component interactions

The system uses a knock-on mechanism: after a component has finished processing a message, processing a new message displaces a previously held message into the downstream queue.

If a downstream queue reaches capacity, the upstream component becomes blocked and cannot accept new qubits until space becomes available. This models backpressure and allows congestion to propagate upstream.

### Data collection

The simulation records, for each run:

<!-- - Queue lengths over time. -->
- Component processing time and utilisation.
- Component blocking time.
- Message arrival and output times.
- Mean latency and individual observed latencies.
- Overall throughput.
- Final queue lengths.

Multiple runs are performed for each value of $\tau$ and the results are averaged.

## Assumptions

1. **Queue dynamics:** All queues are First In First Out (FIFO). If a processed qubit can move into one of many queues, it picks the queue that has least full (relative to the length of that queue). When there is a tie, a random queue is selected
2. **Component unblocking:** When a downstream queue is full it can cause simultaneous blocking of two or more parallel components. When the downstream queue frees up, the system randomally chooses which updtream device is unblocked.
3. **Unordered queues:** Only queue lengths are tracked. FIFO ordering is not explicitly modelled because the analysis focuses on aggregate performance.
4. **Initially empty system:** All queues and components start empty, which introduces an initial transient that may affect measured performance.
5. **Zero transfer time:** Travel time between components is negligible.
6. **Single-server components:** Each component processes at most one message at a time.
7. **Stochastic arrivals and service times:** Arrivals and processing times follow an exponential distribution in line with 'mean-time-between-events' modelling.

## Validation

**Conservation check.** At any time, the number of messages that have entered the system should equal the number that have exited plus the number still present in queues or components:

$$
N_{\mathrm{in}} =
N_{\mathrm{out}} +
N_{\mathrm{queues}} +
N_{\mathrm{components}}
$$

The component count includes messages currently held or being processed at each stage, with at most one held message per component.

**Limiting behaviour.** For sufficiently large $\tau$, arrivals are infrequent and the system is input-limited, so throughput should approach $1/\tau$. At higher arrival rates, throughput is limited by the processing capacity of the system.

**Analytic check.** We can do some basic initial analysis by checking average processing times for each component. For lognormal distributions parameterised by $\mu, \sigma$, the average is  $\exp(\mu + \sigma^2/2)$. For normal distributions it is $\mu$ and for exponentials parameterised by $\tau$ as above, mean arrival time is naturally $\tau$. When components are in parallel this creates an effective processing time that is greater than the time of the individual components. For components with average processing times $\mu _1, \mu _2$, the effective average processing time $\mu _t$ is given by $\mu _t = \mu _1 + \mu _2$
 

# Results and Analysis

For the analysis we focus on a set of systems. A linear system, a parallel system, and a system with multiple sources

| Configuration | Max Arrival Rate ($\mu s$) | Max Throughput |Decoding Rate ($\mu ^{-1}s$)
|---|---|---|---|
| Linear |2.0 - 2.3 | | |
| Parallel | 1.5 - 1.8 | | |
| Multiple Source | 4.1 - 4.5 |  | |
 

## Linear

![Linear Config](figs/linear/linear_config.png)
![Average queue lengths](figs/linear/avg_queue_lengths.png)
![Throughput](figs/linear/decoding_rate.png)
![Total latency](figs/linear/latency.png)
![Latency measured from entry into Stage A](figs/linear/latency_from_a.png)
![Component utilisation](figs/linear/component_utilisation.png)

## Parallel

![Parallel Config](figs/parallel/parallel_config.png)
![Average queue lengths](figs/parallel/avg_queue_lengths.png)
![Throughput](figs/parallel/decoding_rate.png)
![Total latency](figs/parallel/latency.png)
![Latency measured from entry into Stage A](figs/parallel/latency_from_a.png)
![Component utilisation](figs/parallel/component_utilisation.png)

## Multiple Source

![Multi Source Config](figs/multiple_source/multiple_source_config.png)
![Average queue lengths](figs/multiple_source/avg_queue_lengths.png)
![Throughput](figs/multiple_source/decoding_rate.png)
![Total latency](figs/multiple_source/latency.png)
![Latency measured from entry into Stage A](figs/multiple_source/latency_from_a.png)
![Component utilisation](figs/multiple_source/component_utilisation.png)

### 1. Queue dynamics and blocking

![Average queue lengths](figs/linear/avg_queue_lengths.png)


For small values of $\tau$, the system receives messages faster than it can process them. Stage B is the primary bottleneck: its queue remains close to capacity, frequently blocking Stage A and causing messages to accumulate in the A queue.

Stage C generally clears its queue more quickly than Stage B, so its queue remains comparatively small.

As $\tau$ increases towards approximately $2.0$ – $2.2\,\mu s$, Stage B begins to clear its queue more consistently. Blocking of Stage A decreases, allowing the backlog at A to stabilise.

For larger values of $\tau$, the system becomes increasingly underutilised. Queues are cleared more frequently, components spend more time idle, and downstream blocking becomes less common.

### 2. Throughput

![Throughput](figs/linear/decoding_rate.png)

The maximum observed throughput is approximately

$$
0.47\ \text{messages}/\mu s,
$$

which matches the analytic bound $1/\mathbb{E}[S_B] \approx 0.472$ derived above.

For small $\tau$, the system operates near this limit. Additional arrivals cannot increase the output rate because Stage B limits the processing capacity. Instead, excess arrivals accumulate in the upstream queue.

As $\tau$ increases towards approximately $2.0$ – $2.3\,\mu s$, throughput begins to decrease as the system transitions towards an input-limited regime.

For $\tau$ above approximately $2.5\,\mu s$, queues are generally short and throughput approaches

$$
R \approx \frac{1}{\tau}.
$$

In this regime, throughput is determined by how frequently messages arrive rather than by the processing capacity of the components.

### 3. Latency

![Total latency](figs/linear/latency.png)

![Latency measured from entry into Stage A](figs/linear/latency_from_a.png)

Latency is the elapsed time between a message entering the system and its output being produced by Stage C.

For small $\tau$, latency is high and can increase throughout the simulation. The input rate exceeds the sustainable processing rate, so the queue at A grows and later arrivals wait longer.

Between approximately $2.0$ and $2.5\,\mu s$, latency decreases substantially and stabilises at around $20\,\mu s$ in the observed results. This corresponds to reduced queueing delays as Stage B becomes less congested and Stage A is blocked less frequently.

At larger values of $\tau$, queueing delays become small. As arrivals become infrequent, the mean latency approaches the total mean processing time across the three stages ($1.85 + 2.12 + 1.5 \approx 5.5\,\mu s$), assuming the system is otherwise empty

Latency measured from entry into Stage A excludes the time spent waiting in the initial A queue. Comparing the two measures shows how much of the total latency is due to upstream queueing, which is particularly significant under heavy load, where the A queue dominates the waiting time.

### 4. Component utilisation

![Component utilisation](figs/linear/component_utilisation.png)

Component utilisation is the proportion of simulated time that a component spends processing messages.

Across the tested values of $\tau$, Stage B has the highest utilisation, followed by Stage A. Stage C has significantly lower utilisation, indicating that it generally has sufficient capacity for the messages it receives.

For small $\tau$, Stage B operates close to full utilisation, and its limited capacity causes upstream congestion and blocking.

Near the transition to stable operation, Stage B begins to clear its queue intermittently and spends more time idle. Utilisation across the system decreases as the arrival rate falls.

For large $\tau$, utilisation decreases further because components frequently finish processing before additional messages arrive.

### 5. Queue lengths over time

The following plots illustrate the different operating regimes.

#### High arrival rate: $\tau = 0.2\,\mu s$

![Queue lengths for tau 0.2](plots/queue_0-2.png)

The arrival rate is high relative to the system's processing capacity. Stage B remains congested, and the queue at A accumulates a backlog.

#### Near the stability threshold: $\tau = 2.15\,\mu s$

![Queue lengths for tau 2.15](plots/queue_2-15.png)

The system operates near its capacity limit. Stage B is less persistently congested, allowing Stage A to process incoming messages without sustained backlog growth.

#### Low arrival rate: $\tau = 4\,\mu s$

![Queue lengths for tau 4](plots/queue_4.png)

The system is underloaded. Queues are generally short, and components frequently become idle between messages.

## Conclusion

Stage B is the primary bottleneck in the pipeline. Its mean service time limits the maximum sustainable throughput to approximately $0.47$ messages per microsecond, in agreement with the analytic bound.

When the mean inter-arrival time is too small, the system becomes overloaded: the A queue grows, latency increases, and Stage B remains close to full utilisation. Around $\tau = 2.0$ – $2.2\,\mu s$, the system approaches the transition to stable operation. At larger values of $\tau$, queueing delays and utilisation decrease, and throughput becomes limited by the arrival rate.

These results illustrate the trade-off between throughput, latency, and utilisation, and show how simulation can identify bottlenecks and estimate the maximum sustainable input rate of a multistage processing system.

## Future Work
- Track individual qubits. Allows us get more accurate latency tracking when different branches have different processing distributions
- Implement multi-stage parallel processing. Same qubit must complete both stages before moving onto next one
- Investigate effect of distribution varience
- INtroduce feedback loops (for failed processing)