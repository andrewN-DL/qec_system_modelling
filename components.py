import numpy as np

class Source:
    def __init__(self, tau):
        self.tau = tau

    def next_arrival(self):
        return np.random.exponential(scale=self.tau)


class Component:

    def __init__(
            self, 
            config: dict={
                'max_queue_length': 100000,
                'distribution': 'uniform',
                'a': 1.0,
                'b': 1.0,
            }
        ):

        self.max_queue_length = config['max_queue_length']
        self.distribution = config['distribution']
        self.a = config['a']
        self.b = config.get('b', 0.0)

        self.queue = 0
        self.busy = False
        self.stopped = True
        self.blocked = False

        self.processed_qubits = 0

    def sample_distribution(self):
        return self.get_distribution(self.distribution, self.a, self.b)

    # TODO: Avoid using normal as it can lead to negative processing times
    def get_distribution(self, distribution, a, b):
        if distribution == 'uniform':
            return np.random.uniform(a, b)
        elif distribution == 'normal':
            return np.random.normal(loc=a, scale=np.sqrt(b))
        elif distribution == 'lognormal':
            return np.random.lognormal(mean=a, sigma=np.sqrt(b))
        elif distribution == 'constant':
            return a
        else:
            raise ValueError

    def is_available(self):
        return not self.busy and not self.blocked

    def increase_queue(self):
        if self.queue < self.max_queue_length:
            self.queue += 1
            return True

        return False

    def decrease_queue(self):
        if self.queue > 0:
            self.queue -= 1

    def _process_qubit(self):
        self.processed_qubits += 1

    def process_next_qubit(self):
        self.decrease_queue()
        self.busy = True
        self._process_qubit()

        return self.sample_distribution()

    def get_queue_fullness(self):
        if self.max_queue_length == 0:
            return 1.0
        
        return self.queue/self.max_queue_length


class Callbacks:
    def __init__(
            self,
            component_config,
        ):
        self.queue_lengths = {k: [] for k in component_config.keys()}

        self.component_time_on = {k: 0.0 for k in component_config.keys()}

        self.queue_lengths = {k: [] for k in component_config.keys()}

        self.qubit_in_times = []
        self.qubit_out_times = []

        self.latency_from_start = 0
        self.qubit_enter_a_times = []

        self.final_queue_lengths = {k: 0 for k in component_config.keys()}

        self.component_utilisation = {k: 0.0 for k in component_config.keys()}

        self.mean_time_in_system = 0
        self.times_in_system = []

        self.time_stopped = {k: 0 for k in component_config.keys()}


    def process_results(self, time, components):
        self.final_queue_lengths = {k: v.queue for k, v in components.items()}
    
        self.decoding_rate = len(self.qubit_out_times) / time
    
        self.component_utilisation = {k: v/time for k, v in self.component_time_on.items()}
    
        times_in_system = [self.qubit_out_times[i] - self.qubit_in_times[i] for i in range(len(self.qubit_out_times))]
        self.mean_time_in_system = np.mean(times_in_system)

        # print(len(self.qubit_enter_a_times), len(self.qubit_out_times))

        latency_from_a = np.mean([self.qubit_out_times[i] - self.qubit_enter_a_times[i] for i in range(len(self.qubit_out_times))])
        self.mean_latency_from_a = np.mean(latency_from_a)

        self.average_queue_lengths = {k: np.mean(v) for k, v in self.queue_lengths.items()}

        self.time_stopped = {k: v/time for k, v in self.time_stopped.items()}
        

class Configuration:

    def __init__(
            self,
            max_time,
            component_config,
            connections,
            sources,
        ):

        self.component_config = component_config
        self.connections = connections
        self.max_time = max_time

        self.components = {k: Component(v) for k, v in component_config.items()}
        self.finish_times = {k: float('inf') for k in component_config.keys()}

        self.sources = {}
        self.entry_components = []
        for k, v in sources.items():
            self.sources[k] = Source(v['mean_arrival_time'])
            self.finish_times[k] = self.sources[k].next_arrival()

            self.entry_components.append(self.connections[k]['next'][0])

        self.sim_time = 0

    def enter_source(self, source):
        '''
        Event: Qubit arrives in the system
        '''
        self.finish_times[source] = self.sim_time + self.sources[source].next_arrival()

        entry_component = self.connections[source]['next'][0]
        self.components[entry_component].increase_queue()

        # Callbacks
        self.callbacks.qubit_in_times.append(self.sim_time)

        if self.components[entry_component].is_available():
            self._start(entry_component)


    def _start(self, component):
        '''
        Component strarts processing a qubit
        '''
        comp = self.components[component]
        processing_time = comp.process_next_qubit()
        self.finish_times[component] = self.sim_time + processing_time

        # only count busy time up to max_time
        self.callbacks.component_time_on[component] += min(processing_time, self.max_time - self.sim_time)

        # Callbacks
        if component in self.entry_components:
            self.callbacks.qubit_enter_a_times.append(self.sim_time)


    def _unblock_previous(self, component):
        '''
        Recursive function that unblocks an upstream component. This can cause another component further upstream to become unblocked
        '''
        previous_components = self.connections[component]['previous']
        blocked_components = []

        blocked_components = [pc for pc in previous_components if self.components[pc].blocked]

        if len(blocked_components) > 0:
            component_to_unblock = np.random.choice(blocked_components)

            success = self.components[component].increase_queue()

            if success:
                self.components[component_to_unblock].blocked = False

            # Start processing new qubit
            if  self.components[component_to_unblock].queue > 0:
                self._start(component_to_unblock)

            self._unblock_previous(component_to_unblock)


    def finish_processing_qubit(self, component):
        '''
        Event: Component finished processing a qubit
        '''

        self.components[component].busy = False

        # Move to next Queue
        # Check queues in all next connections (currently goes to one with least full relative queue)
        queues = np.array([self.components[c].get_queue_fullness() for c in self.connections[component]['next']])

        # If all full set this component to be blocked. Otherwise add to queue. If queue empty, start next component
        # Final component cant be blocked, nothing to start
        if len(self.connections[component]['next']) == 0:
            self.callbacks.qubit_out_times.append(self.sim_time)
            
        # If there is a queue available
        elif min(queues) < 1.0:
            # Add to queue of smallest portion filled
            min_args = np.where(queues == min(queues))[0]
            queue_added_to = self.connections[component]['next'][np.random.choice(min_args)]
            queue_added_to_component = self.components[queue_added_to]
            queue_added_to_component.increase_queue()
            
            # Start next if available
            if queue_added_to_component.is_available():
                self._start(queue_added_to)
                
        # Else block this component and wait for another downstream event to unblock it    
        else:
            self.components[component].blocked = True
            self.finish_times[component] = float('inf')

        # Process new qubit in queue
        if self.components[component].is_available() and self.components[component].queue > 0:
            self._start(component)

        # Empty/blocked, can not be the next event
        else:
            self.finish_times[component] = float('inf')
                
        # Start previous if blocked
        if not self.components[component].blocked:
            self._unblock_previous(component)

        # Callbacks 
        self.callbacks.queue_lengths[component].append(self.components[component].queue)


    def run(self):
        '''
        Run the simulation
        '''
        self.callbacks = Callbacks(self.component_config)

        while self.sim_time < self.max_time:

            # Find next event
            next_event, event_time = min(self.finish_times.items(), key=lambda kv: kv[1])

            # Stop if next event is after max sim runtime
            if event_time > self.max_time:
                break

            self.sim_time = event_time

            # Start next event
            if next_event in self.sources:
                self.enter_source(next_event)

            else:
                self.finish_processing_qubit(next_event)

        # Aggregate statistics
        self.callbacks.process_results(self.max_time, self.components)

        results = {
            'component_utilisation': self.callbacks.component_utilisation,
            'decoding_rate': self.callbacks.decoding_rate,
            'mean_time_in_system': self.callbacks.mean_time_in_system,
            'mean_latency_from_a': self.callbacks.mean_latency_from_a,
            'average_queue_lengths': self.callbacks.average_queue_lengths,
        }

        return results


# Testing for single run
if __name__=='__main__':

    # component_config = {
    #     'A': {'max_queue_length': 100000000, 'distribution': 'uniform', 'a': 1, 'b': 2},
    #     'B': {'max_queue_length': 100, 'distribution': 'lognormal', 'a': 0.5, 'b': 0.5},
    #     'C': {'max_queue_length': 100, 'distribution': 'constant', 'a': 1.8}
    # }

    # connections = {
    #     'source_1': {'next': ['A']},
    #     'A': {'next': ['B'], 'previous': []},
    #     'B': {'next': ['C'], 'previous': ['A']},
    #     'C': {'next': [], 'previous': ['B']},
    # }

    component_config = {
            'A': {'max_queue_length': 100000000, 'distribution': 'uniform', 'a': 1, 'b': 2},
            'B1': {'max_queue_length': 100, 'distribution': 'lognormal', 'a': 0.5, 'b': 0.5},
            'B2': {'max_queue_length': 100, 'distribution': 'lognormal', 'a': 0.5, 'b': 0.5},
            'C': {'max_queue_length': 100, 'distribution': 'constant', 'a': 1.8}
        }
    
    connections = {
        'source_1': {'next': ['A']},
        'A': {'next': ['B1', 'B2'], 'previous': []},
        'B1': {'next': ['C'], 'previous': ['A']},
        'B2': {'next': ['C'], 'previous': ['A']},
        'C': {'next': [], 'previous': ['B1', 'B2']},
    }

    source = {
        'source_1': {'mean_arrival_time': 2}
    }

    con = Configuration(
        max_time=10000,
        component_config=component_config,
        connections=connections,
        sources=source
    )
    con.run()