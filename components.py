import numpy as np

class Source:
    def __init__(self, lam):
        self.lam = lam

    def next_arrival(self):
        return np.random.exponential(scale=self.lam)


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
        # else:
        #     raise IndexError('Tried to add to a full queue. Qubit dropped')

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

        latency_from_a = np.mean([self.qubit_out_times[i] - self.qubit_enter_a_times[i] for i in range(len(self.qubit_out_times))])
        self.mean_latency_from_a = np.mean(latency_from_a)

        self.average_queue_lengths = {k: np.mean(v) for k, v in self.queue_lengths.items()}

        self.time_stopped = {k: v/time for k, v in self.time_stopped.items()}
        


class Configuration:

    def __init__(
            self,
            max_time,
            mean_arrival_time,
            component_config,
            connections,
        ):

        self.component_config = component_config
        self.connections = connections
        self.max_time = max_time

        self.source = Source(mean_arrival_time)

        self.components = {k: Component(v) for k, v in component_config.items()}
        self.finish_times = {k: float('inf') for k in component_config.keys()}
        self.finish_times['source'] = self.source.next_arrival()

        self.first_component = self.connections['source']['next'][0]

        self.sim_time = 0

    def enter_source(self):
        self.finish_times['source'] = self.sim_time + self.source.next_arrival()

        self.components[self.first_component].increase_queue()

        # Callbacks
        self.callbacks.qubit_in_times.append(self.sim_time)

        if self.components[self.first_component].is_available():
            processing_time = self.components[self.first_component].process_next_qubit()
            self.finish_times[self.first_component] = self.sim_time + processing_time

            # Callbacks
            self.callbacks.qubit_enter_a_times.append(self.sim_time)

            if self.sim_time + processing_time < self.max_time:
                self.callbacks.component_time_on[self.first_component] += processing_time
            else:
                self.callbacks.component_time_on[self.first_component] += (self.max_time - self.sim_time + processing_time)

    def _start(self, component):
        comp = self.components[component]
        processing_time = comp.process_next_qubit()
        self.finish_times[component] = self.sim_time + processing_time

        # only count busy time up to max_time
        self.callbacks.component_time_on[component] += min(processing_time, self.max_time - self.sim_time)

        if component == self.first_component:
            self.callbacks.qubit_enter_a_times.append(self.sim_time)


    def unblock_previous(self, component):
        previous_components = self.connections[component]['previous']
        blocked_components = []

        blocked_components = [pc for pc in previous_components if self.components[pc].blocked]

        if len(blocked_components) > 0:
            component_to_unblock = np.random.choice(blocked_components)

            self.components[component].increase_queue()
            self.components[component_to_unblock].blocked = False

            # Start processing new qubit
            if  self.components[component_to_unblock].queue > 0:
                processing_time = self.components[component_to_unblock].process_next_qubit()
                self.finish_times[component_to_unblock] = self.sim_time + processing_time

                # Callbacks
                if self.sim_time + processing_time < self.max_time:
                    self.callbacks.component_time_on[component_to_unblock] += processing_time
                else:
                    self.callbacks.component_time_on[component_to_unblock] += (self.max_time - self.sim_time + processing_time)

            self.unblock_previous(component_to_unblock)


    def finish_processing_qubit(self, component):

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
                processing_time = queue_added_to_component.process_next_qubit()
                self.finish_times[queue_added_to] = self.sim_time + processing_time

                 # Callbacks
                if self.sim_time + processing_time < self.max_time:
                    self.callbacks.component_time_on[queue_added_to] += processing_time
                else:
                    self.callbacks.component_time_on[queue_added_to] += (self.max_time - self.sim_time + processing_time)
                
        # Else block this component and wait for another downstream event to unblock it    
        else:
            self.components[component].blocked = True
            self.finish_times[component] = float('inf')

        #         # Start previous if blocked
        # if not self.components[component].blocked:
        #     self.unblock_previous(component)

        # Process new qubit in queue
        if self.components[component].is_available() and self.components[component].queue > 0:
            processing_time = self.components[component].process_next_qubit()
            self.finish_times[component] = self.sim_time + processing_time

            if self.sim_time + processing_time < self.max_time:
                self.callbacks.component_time_on[component] += processing_time
            else:
                self.callbacks.component_time_on[component] += (self.max_time - self.sim_time + processing_time)

            if len(self.connections[component]['previous']) == 0:
                self.callbacks.qubit_enter_a_times.append(self.sim_time)
        # Empty, can not be the next event
        else:
            self.finish_times[component] = float('inf')
                
        # Start previous if blocked
        if not self.components[component].blocked:
            self.unblock_previous(component)

        # Callbacks 
        self.callbacks.queue_lengths[component].append(self.components[component].queue)


    def run(self):
        self.callbacks = Callbacks(self.component_config)

        while self.sim_time < self.max_time:

            # next_event = min(self.finish_times, key=self.finish_times.get)
            next_event, event_time = min(self.finish_times.items(), key=lambda kv: kv[1])

            if event_time > self.max_time:
                break

            self.sim_time = event_time

            if next_event == 'source':
                self.enter_source()

            else:
                self.finish_processing_qubit(next_event)

        self.callbacks.process_results(self.max_time, self.components)

        results = {
            'component_utilisation': self.callbacks.component_utilisation,
            'decoding_rate': self.callbacks.decoding_rate,
            'mean_time_in_system': self.callbacks.mean_time_in_system,
            'mean_latency_from_a': self.callbacks.mean_latency_from_a,
            'average_queue_lengths': self.callbacks.average_queue_lengths,
        }

        # print(len(self.callbacks.qubit_in_times), len(self.callbacks.qubit_out_times) + sum([c.queue for c in self.components.values()]))

        return results



if __name__=='__main__':

    # component_config = {
    #     'A': {'max_queue_length': 100000000, 'distribution': 'uniform', 'a': 1.5, 'b': 2.2},
    #     'B': {'max_queue_length': 25, 'distribution': 'lognormal', 'a': 0.5, 'b': 0.5},
    #     'C': {'max_queue_length': 100, 'distribution': 'constant', 'a': 1.0}
    # }

    # connections = {
    #     'source': {'next': ['A']},
    #     'A': {'next': ['B'], 'previous': []},
    #     'B': {'next': ['C'], 'previous': ['A']},
    #     'C': {'next': [], 'previous': ['B']},
    # }

    component_config = {
            'A': {'max_queue_length': 100000000, 'distribution': 'uniform', 'a': 1.5, 'b': 2.2},
            'B1': {'max_queue_length': 25, 'distribution': 'lognormal', 'a': 0.5, 'b': 0.5},
            'B2': {'max_queue_length': 25, 'distribution': 'lognormal', 'a': 0.5, 'b': 0.5},
            'C': {'max_queue_length': 100, 'distribution': 'constant', 'a': 1.0}
        }
    
    connections = {
        'source': {'next': ['A']},
        'A': {'next': ['B1', 'B2'], 'previous': []},
        'B1': {'next': ['C'], 'previous': ['A']},
        'B2': {'next': ['C'], 'previous': ['A']},
        'C': {'next': [], 'previous': ['B1', 'B2']},
    }

    con = Configuration(
        max_time=10000,
        mean_arrival_time=10,
        component_config=component_config,
        connections=connections,
    )
    con.run()