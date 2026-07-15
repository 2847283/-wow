"""与 neat-python 前馈语义一致、面向长时间训练的低分配执行器。"""
from neat.graphs import feed_forward_layers


class AllocationLightFeedForwardNetwork:
    """避免默认 activate() 每节点每帧创建临时 node_inputs 列表。"""

    def __init__(self, inputs, outputs, node_evals):
        self.input_nodes = tuple(inputs)
        self.output_nodes = tuple(outputs)
        self.node_evals = tuple(node_evals)
        self.values = {key: 0.0 for key in self.input_nodes + self.output_nodes}
        self.output_values = [0.0] * len(self.output_nodes)

    def activate(self, inputs):
        if len(self.input_nodes) != len(inputs):
            raise RuntimeError(
                f"Expected {len(self.input_nodes):n} inputs, got {len(inputs):n}"
            )

        index = 0
        while index < len(self.input_nodes):
            self.values[self.input_nodes[index]] = inputs[index]
            index += 1

        node_index = 0
        while node_index < len(self.node_evals):
            node, act_func, bias, response, links = self.node_evals[node_index]
            total = 0.0
            link_index = 0
            while link_index < len(links):
                source, weight = links[link_index]
                total += self.values[source] * weight
                link_index += 1
            self.values[node] = act_func(bias + response * total)
            node_index += 1

        index = 0
        while index < len(self.output_nodes):
            self.output_values[index] = self.values[self.output_nodes[index]]
            index += 1
        return self.output_values

    @classmethod
    def create(cls, genome, config):
        # NEAT stores genes in dictionaries and graph layers as sets.  Sort
        # both so Python's per-process hash seed cannot change floating-point
        # summation order or the resulting policy trajectory.
        connections = sorted(
            gene.key for gene in genome.connections.values() if gene.enabled
        )
        layers, required = feed_forward_layers(
            config.genome_config.input_keys,
            config.genome_config.output_keys,
            connections,
        )
        required_with_inputs = required.union(config.genome_config.input_keys)
        node_evals = []

        for layer in layers:
            for node in sorted(layer):
                node_gene = genome.nodes[node]
                if node_gene.aggregation != "sum":
                    raise ValueError(
                        "AllocationLightFeedForwardNetwork only supports sum aggregation"
                    )
                links = tuple(
                    (source, genome.connections[(source, target)].weight)
                    for source, target in connections
                    if target == node and source in required_with_inputs
                )
                activation = config.genome_config.activation_defs.get(
                    node_gene.activation
                )
                node_evals.append((
                    node,
                    activation,
                    node_gene.bias,
                    node_gene.response,
                    links,
                ))

        return cls(
            config.genome_config.input_keys,
            config.genome_config.output_keys,
            node_evals,
        )
