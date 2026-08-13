from src.controller import Controller
from src.game_env import NUM_ACTIONS


class FakeNet:
    """模拟 neat 网络：activate 返回预设的固定输出向量。"""
    def __init__(self, outputs: list[float]):
        self.outputs = outputs
        self.last_obs = None

    def activate(self, obs):
        self.last_obs = obs
        return self.outputs


def test_act_picks_index_of_max():
    # 输出向量里下标 2 最大 → 动作 2
    c = Controller(FakeNet([0.1, 0.2, 0.9, 0.3, 0.0]))
    assert c.act([0.0] * 11) == 2


def test_act_returns_valid_action_id():
    net = FakeNet([0.5, 0.5, 0.5, 0.5, 0.5])
    c = Controller(net)
    a = c.act([1.0] * 11)
    assert 0 <= a < NUM_ACTIONS


def test_act_ties_pick_lowest_index():
    # 并列最大（下标 1 与 3 同值）→ 取较小下标 1
    c = Controller(FakeNet([0.2, 0.8, 0.1, 0.8, 0.0]))
    assert c.act([0.0] * 11) == 1


def test_act_passes_observation_to_network():
    net = FakeNet([0.0, 1.0, 0.0, 0.0, 0.0])
    c = Controller(net)
    obs = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, -1.0]
    c.act(obs)
    assert net.last_obs == obs


def test_act_consistent_on_repeated_calls():
    """同一观测多次调用，结果应稳定可复现（确定性 argmax）。"""
    net = FakeNet([0.3, 0.7, 0.7, 0.2, 0.1])
    c = Controller(net)
    results = [c.act([0.5] * 11) for _ in range(5)]
    assert all(r == results[0] for r in results)


def test_controller_from_genome_bridges_net(monkeypatch):
    """controller_from_genome 应调用确定性低分配网络并包装。"""
    import src.controller as ctrl_mod

    created = {}
    fake_net = FakeNet([0.0, 0.0, 1.0, 0.0, 0.0])

    class FakeFeedForwardNet:
        @staticmethod
        def create(genome, config):
            created["genome"] = genome
            created["config"] = config
            return fake_net

    monkeypatch.setattr(
        ctrl_mod, "AllocationLightFeedForwardNetwork", FakeFeedForwardNet,
    )

    genome = object()
    config = object()
    c = ctrl_mod.controller_from_genome(genome, config)
    assert created["genome"] is genome and created["config"] is config
    assert c.act([0.0] * 11) == 2  # fake_net 输出下标 2 最大


def test_decide_masks_illegal_argmax_and_records_wall_attempt():
    controller = Controller(FakeNet([0.0, 1.0, 0.4, 0.2, 0.8]))
    decision = controller.decide([0.0, 0.0, 0.0], legal_actions={0, 2, 4})

    assert decision.requested_action == 1
    assert decision.action == 4
    assert decision.attempted_wall is True


def test_decide_keeps_legal_argmax_without_wall_attempt():
    controller = Controller(FakeNet([0.0, 0.1, 0.9, 0.2, 0.8]))
    decision = controller.decide([0.0, 0.0, 0.0], legal_actions={0, 2, 4})

    assert decision.action == decision.requested_action == 2
    assert decision.attempted_wall is False


def test_nonstationary_policy_ignores_stop_output_before_masking_walls():
    controller = Controller(FakeNet([1.0, 0.9, 0.4, 0.2, 0.8]))
    decision = controller.decide(
        [0.0, 0.0, 0.0],
        legal_actions={0, 2, 4},
        allow_stationary=False,
    )

    assert decision.requested_action == 1
    assert decision.action == 4
    assert decision.attempted_wall is True

    legal_direction = Controller(FakeNet([1.0, 0.1, 0.7, 0.2, 0.6])).decide(
        [0.0, 0.0, 0.0],
        legal_actions={0, 2, 4},
        allow_stationary=False,
    )
    assert legal_direction.requested_action == legal_direction.action == 2
    assert legal_direction.attempted_wall is False


def test_old_observations_are_zero_padded_for_v16_network_inputs():
    net = FakeNet([0.0, 0.1, 0.9, 0.2, 0.8])
    net.input_nodes = tuple(range(19))
    controller = Controller(net)
    old_observation = [0.1] * 7

    controller.decide(old_observation, legal_actions={0, 1, 2, 3, 4})

    assert net.last_obs == old_observation + [0.0] * 12

    v12_observation = [0.2] * 11
    controller.decide(v12_observation, legal_actions={0, 1, 2, 3, 4})

    assert net.last_obs == v12_observation + [0.0] * 8

    v13_observation = [0.3] * 15
    controller.decide(v13_observation, legal_actions={0, 1, 2, 3, 4})

    assert net.last_obs == v13_observation + [0.0] * 4

    v16_observation = [0.4] * 19
    controller.decide(v16_observation, legal_actions={0, 1, 2, 3, 4})

    assert net.last_obs == v16_observation
