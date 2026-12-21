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

- Message arrivals from a source.
- Processing completions at individual components.

Arrivals are modelled as a Poisson process with exponentially distributed inter-arrival times. The parameter $\tau$ is the mean time between qubit arrivals for a given source, in microseconds. The mean arrival rate (messages per $\mu s$) is:

$$\frac{1}{\tau}$$

For $n$ independent sources with the same arrival rate, the aggregate arrival rate is:


$$ \lambda_{\mathrm{total}} = \frac{n}{\tau}$$

Each component processes one message at a time, with processing times sampled from the configurable distributions defined in sim config.

The network topology is defined using a directed graph. This allows the simulation to represent linear pipelines, multiple sources merging into a shared pipeline, and parallel processing branches.

Experiments are repeated for each parameter value. Independent simulation runs can be executed in parallel to reduce the time required for analysis.

### Blocking and component interactions

If a downstream queue has available capacity, the message is transferred. If all available downstream queues are full, the completed message remains held at the upstream component, which becomes blocked. The component cannot process another message until the held message can be transferred.

When a downstream queue gains space, a blocked upstream component can transfer its held message and resume operation. If multiple upstream components are blocked while waiting for the same downstream queue, the simulation selects one to unblock.

This mechanism models backpressure and allows congestion to propagate through the network.

### Data collection

For each run, the simulation records:

- Component processing time and utilisation.
- Component blocking time.
- Message arrival and output times.
- Mean latency and time spent in the system.
- Overall throughput.
- Final queue lengths.

Multiple runs are performed for each value of $\tau$ and the results are averaged.

## Assumptions

1. **Queue selection:** When a processed message can be transferred to one of several downstream queues, the simulation selects the queue with the lowest relative fullness. If multiple queues are equally full, one is selected at random.
2. **Component unblocking:** When a downstream queue is full it can cause simultaneous blocking of two or more parallel upstream components. When the downstream queue frees up, the system randomally chooses which updtream device is unblocked.
3. **Unordered queues:** Only queue lengths are tracked. FIFO ordering is not explicitly modelled because the analysis focuses on aggregate performance.
4. **Initially empty system:** All queues and components start empty, which introduces an initial transient that may affect measured performance.
5. **Zero transfer time:** Travel time between components is negligible.
6. **Single-server components:** Each component processes at most one message at a time.
7. **Stochastic arrivals and service times:** Arrivals and processing times follow an exponential distribution (Poisson process) in line with 'mean-time-between-events' modelling.

## Validation

### Conservation check
At any time, the number of messages that have entered the system should equal the number that have exited plus the number still present in queues or components:

$$
N_{\mathrm{in}} =
N_{\mathrm{out}} +
N_{\mathrm{queues}} +
N_{\mathrm{components}}
$$

The component count includes messages currently held or being processed at each stage, with at most one held message per component.

### Limiting behaviour

For sufficiently large $\tau$, arrivals are infrequent and the system is input-limited, so throughput should approach $1/\tau$. At higher arrival rates, throughput is limited by the processing capacity of the system.

**Analytic check.** We can do some basic initial analysis by checking average processing times for each component. For lognormal distributions parameterised by $\mu, \sigma$, the average is  $\exp(\mu + \sigma^2/2)$. For normal distributions it is $\mu$ and for exponentials parameterised by $\tau$ as above, mean arrival time is naturally $\tau$. When components are in parallel this creates an effective processing time that is less than the time of the individual components. For components with average processing times $\mu _1, \mu _2$, the effective average processing time $\mu _t$ is given by $1/\mu _t = 1/\mu _1 + 1/\mu _2$

### Analytic check

The expected processing time of each component provides an initial estimate of its maximum processing rate:

$$R_i = \frac{1}{\mathbb{E}[S_i]}$$

For a lognormal distribution parameterised by the underlying normal mean $\mu$ and standard deviation $\sigma$, the expected processing time is:

$$\mathbb{E}[S] = \exp\left(\mu+\frac{\sigma^2}{2}\right)$$

For a uniform distribution over $[a,b]$:

$$\mathbb{E}[S] = \frac{a+b}{2}$$

For a constant distribution, the expected processing time is simply the constant value.

For components arranged in series, the maximum sustainable throughput is limited by the slowest component.

For identical components operating in parallel, their processing capacities add. For two components with mean processing times $\mu_1$ and $\mu_2$, the combined processing capacity is:

$$R_{\mathrm{parallel}} = \frac{1}{\mu_1}+\frac{1}{\mu_2}$$

The effective bottleneck of the full network is determined by the processing capacity of its stages, taking account of how components are connected.

These calculations provide theoretical estimates against which the simulation results can be compared. Finite buffers, blocking and routing can affect the observed throughput.
 

# Results and Analysis

For the analysis we focus on a set of systems. A linear and parallel system with single sources, and a linear and parallel system with multiple sources

| Configuration | What changes? | Main effect |
|---|---|---|
| Linear | One source, one processing path | Baseline bottleneck and latency |
| Parallel | Two B components | Increases B-stage capacity; C becomes bottleneck |
| Multiple source | Two independent sources | Doubles aggregate arrival rate |
| Multi-source parallel | Two sources and two B components | Combines increased input load with increased B-stage capacity |

Below is a 

| Configuration | Critical $\tau$ ($\mu s$) |Decoding Rate @ Latency=50 $\mu s$ ($\mu s^{-1}$)|Decoding Rate @ Latency=10 $\mu s$ ($\mu s^{-1}$)| Max Decoding Rate ($\mu s$) |
|---|---|---|---|---|
| Linear |2.0 - 2.3| 0.45| 0.33|0.47 |
| Parallel |1.5 - 1.8| 0.56 | 0.47 |0.58 |
| Multiple Source |4.1 - 4.5| 0.45 | 0.33| 0.47|
| Multi-Source Parallel |3.0 - 3.5| 0.58 | 0.47 |0.58 |

## General Behaviour


### 1. Throughput

![Throughput](figs/linear/decoding_rate.png)

This maximum throughput of the system is limited by inidividual component processing times. For a component with processing time distribution S, throughput is limited by $1/\mathbb{E}[S]$. For arrival rates higher than this, queues fill up, blocking upstream components. This limits maximum throughput of the system.

For linear systems, this bottleneck was B, with average processing time around $\bar t_p = \exp(0.5 + 0.5^2/2) \approx 2.11$, giving $1/\bar t_p \approx 0.472$. For parallel systems we can approximate the parallel components as one composite component,with an increased processing speed and component C becomes the bottleneck, with $\bar t_p = 1.7$, giving $1/\bar t_p \approx 0.588$.

For small $\tau$, the system operates near this limit. Additional arrivals cannot increase the output rate because the bottleneck component limits the processing capacity. Instead, excess arrivals accumulate in the upstream queue.

As $\tau$ increases above this limit, throughput begins to decrease as the system transitions towards an input-limited regime. We call the value of $\tau$ where this transition occurs the critical value, $\tau _C$. As we continue to increase $\tau$ beyond $\tau _C$, queues are generally short and throughput approaches

$$
R \approx \frac{1}{\tau}.
$$

In this regime, throughput is determined by how frequently messages arrive rather than by the processing capacity of the components.

### 2. Queue dynamics and blocking

![Average queue lengths](figs/linear/avg_queue_lengths.png)

For small values of $\tau$, the system receives messages faster than it can process them. Queues build up and slowest components quickly reach capacity, blocking upstream components. In this regime, queues source components (Component A) continue to build. As the buffer size is infinite queues increase more quickly with smaller $\tau$. Due to this we leave out average queue lengths for A in our plots

As $\tau$ iapproaches $\tau _C$, average queue length in the bottleneck component sharply falls to the point where the components are maintaining a queue length below the buffer capacity. This prevents blocking of upstream components. 

For larger values of $\tau$, the system becomes increasingly underutilised. Queues are cleared more frequently, components spend more time idle, and downstream blocking becomes less common.

Larger variance can also affect queue lengths. When a component takes an especially long time to process a qubit, this can cause lots of qubits to pile up behind it which may take a long time to clear.

Average queue lengths for parallel components are identical due to the symmetry between them (smae distribution, buffer size)


### 3. Latency

![Total latency](figs/linear/latency.png)

![Latency measured from entry into Stage A](figs/linear/latency_from_a.png)

Latency is the elapsed time between a message entering the system and its output being produced by the final component.

For small $\tau$, latency is high and can increase throughout the simulation. The input rate exceeds the sustainable processing rate, so the input queues grow and later arrivals wait longer.

Around $\tau _C$, latency decreases substantially and stabilises in the observed results. This corresponds to reduced queueing delays as bottleneck components become less congested and upstream components are blocked less frequently.

At larger values of $\tau$, queueing delays become small. As arrivals become infrequent, the mean latency approaches the total mean processing time across each component, assuming the system is otherwise empty. Note - for parallel components we only consider one branch

Latency measured from entry into Stage A excludes the time spent waiting in the initial A queue. Comparing the two measures shows how much of the total latency is due to upstream queueing, which is particularly significant under heavy load, where the A queue dominates the waiting time.

### 4. Component utilisation

![Component utilisation](figs/linear/component_utilisation.png)

Component utilisation is the proportion of simulated time that a component spends processing messages. This does not include times where the component is blocked

Utilisation is generally higher for components with higher mean processing times. Below $\tau _C$ bttleneck components always have utilisaition at around 1. They are constantly processing messages as queues are always full. Downstream components clear their queues and are idle, while upstream component remain blocked

Near $\tau _C$, bottleneck components begin to clear their queues intermittently and spend more time idle. Utilisation across the system decreases as the arrival rate falls.

For large $\tau$, utilisation decreases further because components frequently finish processing before additional messages arrive.

### 5. Throughput–latency trade-off

![Decoding rate vs latency](figs/multi_source_parallel/latency_v_decoding_rate.png)

An important performance trade-off is the relationship between decoding rate and latency. Increasing the arrival rate allows the system to process more messages per unit time, but also increases the time messages spend waiting in queues.

For low arrival rates (large $\tau$), the system is relatively underutilised. Messages pass through the pipeline with little queueing delay, giving low latency but also a relatively low decoding rate.

As $\tau$ decreases, the aggregate arrival rate increases and the decoding rate rises. However, components become increasingly utilised and queues begin to build. Consequently, latency increases.

This effect becomes particularly pronounced as the system approaches its critical arrival rate, $\tau_C$. Near this point, the pipeline operates close to its maximum sustainable throughput. Even a small increase in the input rate can cause a substantial increase in queueing delays.

For the multi-source parallel configuration, the theoretical bottleneck is component C, with a maximum processing rate of approximately:

$$R_{\max} = \frac{1}{1.7} \approx 0.588 \text{ messages}/\mu s$$

With two sources, each having mean inter-arrival time $\tau$, the aggregate arrival rate is $2/\tau$. The approximate stability boundary is therefore:

$$\frac{2}{\tau_C} = 0.588$$

giving:

$$\tau_C \approx 3.4\,\mu s$$

The simulation results demonstrate the sharp increase in latency around this point. For example, at $\tau=3.5\,\mu s$, the decoding rate is approximately $0.571$ messages/$\mu s$, with a mean latency of $34.4\,\mu s$. At $\tau=3.4\,\mu s$, the decoding rate increases only slightly to $0.584$ messages/$\mu s$, but mean latency rises to approximately $104.2\,\mu s$.

This demonstrates that operating close to maximum throughput can come at a significant latency cost. The maximum achievable decoding rate is therefore not necessarily the most useful operating point. In practice, a suitable operating point would balance throughput against an acceptable latency requirement.

## Individual results

### Linear

The linear configuration represents a single-source, three-stage processing pipeline. Every message passes through A, B and C in sequence. The processing capacity of each stage determines the maximum sustainable throughput, with B acting as the bottleneck because it has the lowest processing capacity. This configuration provides a baseline against which the effects of parallel processing and multiple sources can be compared.

![Linear Config](figs/linear/linear_config.png)

| Component | Distribution |Queue Capacity|
|---|---|---|
|A|Uniform(1, 2)|$\inf$|
|B|Lognormal(0.5, 0.5)|100|
|C|Constant(1.7)|50|

![Average queue lengths](figs/linear/avg_queue_lengths.png)
![Throughput](figs/linear/decoding_rate.png)
![Total latency](figs/linear/latency.png)
![Latency measured from entry into Stage A](figs/linear/latency_from_a.png)
![Component utilisation](figs/linear/component_utilisation.png)
![Decoding rate vs latency](figs/linear/latency_v_decoding_rate.png)

### Parallel

The parallel configuration introduces two identical B components operating simultaneously. Messages arriving from A are distributed between B1 and B2, which both feed into C.

This increases the combined processing capacity of stage B. However, the maximum throughput of the complete system is still limited by C, which is shared by both branches. Consequently, the bottleneck moves from B to C.

The main benefit of parallel processing is therefore an increase in sustainable throughput. It also reduces queueing around the B stage, particularly when the arrival rate is close to the system's processing capacity. The processing time of an individual message along its chosen branch is not halved

![Parallel Config](figs/parallel/parallel_config.png)

| Component | Distribution |Queue Capacity|
|---|---|---|
|A|Uniform(1, 2)|$\inf$|
|B1|Lognormal(0.5, 0.5)|100|
|B2|Lognormal(0.5, 0.5)|100|
|C|Constant(1.7)|50|

![Average queue lengths](figs/parallel/avg_queue_lengths.png)
![Throughput](figs/parallel/decoding_rate.png)
![Total latency](figs/parallel/latency.png)
![Latency measured from entry into Stage A](figs/parallel/latency_from_a.png)
![Component utilisation](figs/parallel/component_utilisation.png)
![Decoding rate vs latency](figs/parallel/latency_v_decoding_rate.png)

### Multiple Source

The multiple-source configuration introduces two independent sources, each generating messages with mean inter-arrival time \(\tau\). Both sources feed into the same downstream processing pipeline.

Since the sources operate independently, the aggregate arrival rate is twice that of a single source:

$$\lambda_{\mathrm{total}}=\frac{2}{\tau}$$

The processing capacity of the downstream components remains unchanged. Therefore, the system reaches its bottleneck at a larger value of \(\tau\) compared with the single-source configuration. In other words, each source can generate messages less frequently while the combined system still receives the same total arrival rate.

This configuration demonstrates how increasing the number of input streams affects congestion and the sustainable arrival rate of a shared processing pipeline.

![Multi Source Config](figs/multiple_source/multiple_source_config.png)

| Component | Distribution |Queue Capacity|
|---|---|---|
|A1|Uniform(1, 2)|$\inf$|
|A2|Uniform(1, 2)|$\inf$|
|B|Lognormal(0.5, 0.5)|100|
|C|Constant(1.7)|50|

![Average queue lengths](figs/multiple_source/avg_queue_lengths.png)
![Throughput](figs/multiple_source/decoding_rate.png)
![Total latency](figs/multiple_source/latency.png)
![Latency measured from entry into Stage A](figs/multiple_source/latency_from_a.png)
![Component utilisation](figs/multiple_source/component_utilisation.png)
![Decoding rate vs latency](figs/multiple_source/latency_v_decoding_rate.png)

### Multi-source Parallel

This configuration combines multiple independent sources with parallel processing at stage B. The two sources feed into separate A components, which then distribute messages across two parallel B components. Both B components feed into the shared final component C.

The additional B component increases the processing capacity available before C. However, because both branches share C, the final component ultimately limits the system's throughput.

Compared with the single-source parallel configuration, the aggregate arrival rate is doubled for the same value of $\tau$. The critical value of $\tau$ therefore increases, while the maximum sustainable throughput remains constrained by C.

This configuration demonstrates how parallel processing can accommodate a higher aggregate input rate without increasing the capacity of the final processing stage.

![Multi-source parallel Config](figs/multi_source_parallel/multi_source_parallel_config.png)

| Component | Distribution |Queue Capacity|
|---|---|---|
|A1|Uniform(1, 2)|$\inf$|
|A2|Uniform(1, 2)|$\inf$|
|B1|Lognormal(0.5, 0.5)|100|
|B2|Lognormal(0.5, 0.5)|100|
|C|Constant(1.7)|50|

![Average queue lengths](figs/multi_source_parallel/avg_queue_lengths.png)
![Throughput](figs/multi_source_parallel/decoding_rate.png)
![Total latency](figs/multi_source_parallel/latency.png)
![Latency measured from entry into Stage A](figs/multi_source_parallel/latency_from_a.png)
![Component utilisation](figs/multi_source_parallel/component_utilisation.png)
![Decoding rate vs latency](figs/multi_source_parallel/latency_v_decoding_rate.png)


## Conclusion

The results demonstrate that the sustainable throughput of a network is determined by its bottleneck component. Increasing the number of parallel processing components can increase the capacity of a stage and move the bottleneck further downstream. However, adding more sources increases the aggregate arrival rate without necessarily increasing the processing capacity of the network.

The simulations also show how congestion affects queue lengths, component utilisation and message latency. When the arrival rate approaches the processing capacity of the bottleneck, queueing delays increase substantially. Once the arrival rate falls below the sustainable capacity, queues become shorter and latency decreases.

Overall, the simulation provides a flexible framework for investigating how network topology, processing capacity, arrival rates and finite buffers influence the performance of a multi-stage processing system. Although the model is motivated by quantum readout processing, it is currently an abstract queueing model rather than a detailed simulation of a particular quantum computer.

## Future Work
- Track individual qubits. Allows us get more accurate latency tracking when different branches have different processing distributions
- Implement multi-stage parallel processing. Same qubit must complete both stages before moving onto next one
- Investigate effect of distribution varience
- Introduce feedback/retry loops (for failed processing)
- Try different control strategies for unblocking/feed forward