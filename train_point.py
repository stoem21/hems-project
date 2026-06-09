import pandas as pd
import numpy as np
import json
import argparse

from hems_env import HEMSEnv, BatterySpec, ForecastConfig, ForecastErrorConfig, TimeFeatureConfig
from train_helper import build_customer_segments,split_customer_train_1p5y_val_0p5y_test_1y,build_start_pools_in_range \
,PersistentBalancedSampler, eval_plan_from_test_pools, pad_subplans, save_checkpoint, split_plan
from tianshou.policy import DDPGPolicy, SACPolicy, TD3Policy
from tianshou.exploration import GaussianNoise
from tianshou.utils.net.common import Net
from tianshou.utils.net.continuous import Actor, ActorProb, Critic
from datetime import datetime
from tianshou.data import Collector, VectorReplayBuffer
from tianshou.env import DummyVectorEnv
from tianshou.policy.base import policy_within_training_step
import torch
from torch.optim.lr_scheduler import CosineAnnealingLR
from dataclasses import replace

def build_policy(env,alg,alg_param={
    "tau":0.005,
    "gamma":0.99,
    "alpha":0.2,
    "policy_noise":0.2,
    "noise_clip":0.5,
    "update_actor_freq":2,
},device="cpu",epochs=100):
    # --- Build policy ---
    obs_dim = int(np.prod(env.observation_space.shape))
    act_dim = int(np.prod(env.action_space.shape))
    total_updates = epochs * 60 * int(env.episode_len_steps)


    net_a = Net(obs_dim, hidden_sizes=[256, 256], device=device)
    if alg == "SAC":
        actor = ActorProb(net_a, action_shape=act_dim, max_action=1.0,unbounded=False, device=device).to(device)
    else:
        actor = Actor(net_a, action_shape=act_dim, max_action=1.0, device=device).to(device)

    net_c1 = Net(obs_dim + act_dim, hidden_sizes=[256, 256], device=device)
    critic1 = Critic(net_c1, device=device).to(device)

    net_c2 = Net(obs_dim + act_dim, hidden_sizes=[256, 256], device=device)
    critic2 = Critic(net_c2, device=device).to(device)

    actor_optim = torch.optim.Adam(actor.parameters(), lr=3e-4)
    critic1_optim = torch.optim.Adam(critic1.parameters(), lr=3e-4)
    critic2_optim = torch.optim.Adam(critic2.parameters(), lr=3e-4)

    actor_sched   = CosineAnnealingLR(actor_optim,   T_max=total_updates, eta_min=1e-5)
    critic1_sched = CosineAnnealingLR(critic1_optim, T_max=total_updates, eta_min=1e-5)
    critic2_sched = CosineAnnealingLR(critic2_optim, T_max=total_updates, eta_min=1e-5)


    policy = None
    if alg == 'TD3':
        policy = TD3Policy(
            actor=actor,
            actor_optim=actor_optim,
            critic=critic1,
            critic_optim=critic1_optim,
            critic2=critic2,
            critic2_optim=critic2_optim,
            tau=alg_param["tau"],
            gamma=alg_param["gamma"],
            exploration_noise=GaussianNoise(sigma=0.1),
            policy_noise=alg_param["policy_noise"],
            noise_clip=alg_param["noise_clip"],
            update_actor_freq=alg_param["update_actor_freq"],
            action_space=env.action_space,
        ).to(device)

    if alg == 'SAC':
        target_entropy = float(-act_dim)
        log_alpha = torch.zeros(1, requires_grad=True, device=device)
        alpha_optim = torch.optim.Adam([log_alpha], lr=3e-4)

        policy = SACPolicy(
            actor=actor,
            actor_optim=actor_optim,
            critic=critic1,
            critic_optim=critic1_optim,
            critic2=critic2,
            critic2_optim=critic2_optim,
            tau=alg_param["tau"],
            gamma=alg_param["gamma"],
            # alpha=alg_param["alpha"],
            alpha=(target_entropy, log_alpha, alpha_optim),
            # target_entropy=-1,
            action_space=env.action_space,
        ).to(device)

    if alg == 'DDPG':
        policy = DDPGPolicy(
            actor=actor,
            actor_optim=actor_optim,
            critic=critic1,
            critic_optim=critic1_optim,
            tau=alg_param["tau"],
            gamma=alg_param["gamma"],
            exploration_noise=GaussianNoise(sigma=0.1),
            action_space=env.action_space,
        ).to(device)

    return policy , [actor_sched,critic1_sched,critic2_sched,]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data_path", required=True, help="Path to full_df parquet/csv with columns: customer_id,dt,load,pv,price")
    ap.add_argument("--clusters", required=True, help="JSON mapping cluster_id -> list of customer_id")
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--horizon_hours", type=int, default=8)
    ap.add_argument("--num_envs", type=int, default=4)
    ap.add_argument("--forecast_style", type=str, required=True)
    ap.add_argument("--alg", type=str, required=True)
    ap.add_argument("--device", type=str, default="mps")
    ap.add_argument("--reward_mode", type=str, default="saving")
    # ap.add_argument("--per_customer_cap", type=int, default=20)
    # ap.add_argument("--grid", type=int, default=48)  # random-start on 1-day grid
    # ap.add_argument("--train_frac", type=float, default=0.8)
    # ap.add_argument("--warmup_steps", type=int, default=20000)
    # ap.add_argument("--buffer_size", type=int, default=500000)
    # ap.add_argument("--batch_size", type=int, default=256)
    # ap.add_argument("--update_per_step", type=float, default=1.0)
    # ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    print(args.data_path)

    rng = np.random.default_rng(42)
    df = pd.read_csv(args.data_path)
    full_df = df.drop(df.columns[0], axis=1)
    with open(args.clusters, "r", encoding="utf-8") as f:
        cluster_to_customers = json.load(f)
    # keys might be strings in JSON
    cluster_to_customers = {int(k): [int(x) for x in v] for k, v in cluster_to_customers.items()}
    battery = BatterySpec(
        capacity_kwh=13.5,
        p_ch_max_kw=4.6,
        p_dis_max_kw=4.6,
        eta_ch=1,
        eta_dis=1,
        soc_min=0.10,
        soc_max=0.90,
    )
    forecast_cfg = ForecastConfig(
        horizon_hours=args.horizon_hours,       # change to 4/8/12/16
        include_pv=True,
        include_load=True,
        style="point",          # "interval" if you want low/high
        interval_pct=0.10,
    )
    ferr = ForecastErrorConfig(
        enabled = True,
        random = True,
        error_types = ("noise",),
        pv_error_pct = 0.05,
        load_error_pct = 0.05,
        bias_sign = +1,
        drift_sign = +1,
        noise_clip = 9999,
        )
    tfeat = TimeFeatureConfig(include_doy=False, include_tod=True, include_dow=True)

    reward_scale = {
        'saving':    1,
        'composite': 1,
    }
    scale = reward_scale.get(args.reward_mode, 1.0)

    env = HEMSEnv(
        df=full_df,
        episode_len_steps=336,
        action_type="continuous",
        discrete_bins=3,
        allow_grid_charge=True,
        random_start=False,          # we will use schedule
        start_index=None,
        init_soc="random",           # random init SoC
        init_soc_range=(0, 1),
        log_enabled=True,
        battery_spec=battery,
        forecast_cfg=forecast_cfg,
        forecast_err_cfg=replace(ferr),
        time_feature_cfg=tfeat,
        reward_mode=args.reward_mode,
        reward_scale=scale
    )

    def make_env(i):
        return HEMSEnv(
        df=full_df,
        episode_len_steps=336,
        action_type="continuous",
        discrete_bins=3,
        allow_grid_charge=True,
        random_start=False,          # we will use schedule
        start_index=None,
        init_soc="random",           # random init SoC
        init_soc_range=(0, 1),
        log_enabled=True,
        battery_spec=battery,
        forecast_cfg=forecast_cfg,
        forecast_err_cfg=replace(ferr),
        time_feature_cfg=tfeat,
        seed=42+i,
        reward_mode=args.reward_mode,
        reward_scale=scale
    )
    # import pdb;pdb.set_trace()
    segments = build_customer_segments(full_df)
    need_len = env.episode_len_steps + env.horizon_steps + 1
    cust_train_pools = {}
    cust_val_pools   = {}
    cust_test_pools  = {}
    for cid, (seg_s, seg_e) in segments.items():
        # print('cid',cid)
        train_r, val_r, test_r = split_customer_train_1p5y_val_0p5y_test_1y(
            full_df, seg_s, seg_e, dt_col="dt"
        )
        if train_r is None:
            # import pdb;pdb.set_trace()
            continue

        tr_s, tr_e = train_r
        tr_non, tr_cand = build_start_pools_in_range(
            tr_s, tr_e,
            need_len=need_len,
            episode_len=env.episode_len_steps,
            grid=48,
        )
        cust_train_pools[int(cid)] = {"non": tr_non, "rand": tr_cand}

        if val_r is not None:
            va_s, va_e = val_r
            va_non, va_cand = build_start_pools_in_range(
                va_s, va_e,
                need_len=need_len,
                episode_len=env.episode_len_steps,
                grid=48,
            )
            cust_val_pools[int(cid)] = {"non": va_non, "rand": va_cand}

        if test_r is not None:
            te_s, te_e = test_r
            te_non, te_cand = build_start_pools_in_range(
                te_s, te_e,
                need_len=need_len,
                episode_len=env.episode_len_steps,
                grid=48,
            )
            cust_test_pools[int(cid)] = {"non": te_non, "rand": te_cand}

    policy,scheduler = build_policy(env,args.alg,{
        "tau":0.005,
        "gamma":0.99,
        "alpha":0.2,
        "policy_noise":0.2,
        "noise_clip":0.5,
        "update_actor_freq":2,
    },device=args.device,epochs=args.epochs)

    now = datetime.now()
    run_dt = now.strftime("%m%d_%H%M")

    train_envs = DummyVectorEnv([lambda i=i: make_env(i) for i in range(args.num_envs)])
    buffer = VectorReplayBuffer(total_size=500000, buffer_num=args.num_envs)
    train_collector = Collector(policy, train_envs, buffer, exploration_noise=True)

    # Warmup: fill buffer with random experience
    print("start warm up")
    train_collector.collect(n_step=20000, random=True,reset_before_collect=True)

    # Evaluation collector (reuse same env, but set schedule each time and disable exploration noise)
    eval_collector = Collector(policy, env, exploration_noise=False)


    # =========================
    # >>> ADDED: create persistent sampler ONCE (before epoch loop)
    # =========================
    sampler = PersistentBalancedSampler(
        cluster_to_customers=cluster_to_customers,
        pools=cust_train_pools,   # TRAIN pools only (year1-2)
        ratio_non=3,
        ratio_rand=1,
        per_customer_cap=20,
        seed=42,
    )

    stat = []
    best_eval = -99999
    total_env_steps = 0
    print("start epoch 1")
    csv_data = {
        "epoch":[],
        "mean_val_return":[],
        "train_ep_rew":[],
        "eval_ep_rew":[],
        "algorithm":[],
        "strategy":[],
        "seed":[],
    }
    save_path = f"checkpoints_point100_2/{run_dt}_{args.reward_mode}_{args.alg}_{args.forecast_style}{args.horizon_hours}"
    for epoch in range(1, args.epochs + 1):
        # --- Build balanced train plan ---
        plan = sampler.sample_epoch(60)
        subplans = pad_subplans(split_plan(plan, args.num_envs), rng)
        k_total = len(plan)  # (ควร ~ episodes_per_cluster * num_clusters)

        for i, sp in enumerate(subplans):
            # print('num',i)
            train_envs.workers[i].env.set_episode_plan(sp, on_empty="random", strict_slice_check=True)
        train_collector.reset_env()
        # import pdb;pdb.set_trace()

        res = train_collector.collect(n_episode=k_total)
        stat.append(res)
        steps = int(res.n_collected_steps)

        # Update policy proportional to steps collected
        updates = int(0.01 * steps)
        with policy_within_training_step(policy):
            for _ in range(updates):
                policy.update(256, buffer)
                for sch in scheduler:
                    sch.step()

        # --- Quick eval on test pools (smaller) ---
        eval_plan = eval_plan_from_test_pools(
            cluster_to_customers=cluster_to_customers,
            cust_test_pools=cust_val_pools,
            episodes_per_cluster=max(5, 60 // 6),
            episode_len=env.episode_len_steps,
            seed=9999,
        )
        env.set_episode_plan(eval_plan, on_empty="random", strict_slice_check=True)
        eval_collector.reset_env()

        with torch.no_grad():
            eval_res = eval_collector.collect(n_episode=len(eval_plan))

        # reward is negative cost in this env
        train_ep_rew = res.returns_stat.mean
        eval_ep_rew = eval_res.returns_stat.mean
        total_env_steps += steps

        save_checkpoint(save_path,"latest.pt", policy, epoch, total_env_steps, eval_ep_rew, sampler)

        if eval_ep_rew > best_eval:
            best_eval = eval_ep_rew
            save_checkpoint(save_path,"best.pt", policy, epoch, total_env_steps, best_eval, sampler)

        if epoch%5==0:
            save_checkpoint(save_path,f"ckpt{epoch}.pt", policy, epoch, total_env_steps, best_eval, sampler)

        print(
            f"[Epoch {epoch:03d}] "
            f"train_eps={int(res.n_collected_episodes)} train_steps={steps} "
            f"train_ep_rew={train_ep_rew:.4f} "
            f"eval_eps={int(eval_res.n_collected_episodes)} eval_ep_rew={eval_ep_rew:.4f}"
        )
        csv_data["epoch"].append(epoch)
        csv_data["mean_val_return"].append(eval_ep_rew)
        csv_data["train_ep_rew"].append(train_ep_rew)
        csv_data["eval_ep_rew"].append(eval_ep_rew)
        csv_data["algorithm"].append(args.alg)
        csv_data["strategy"].append(args.forecast_style)
        csv_data["seed"].append(run_dt)
        cov = sampler.non_overlap_coverage_report()
        print(f"[Coverage non-overlap train] mean={cov['mean']:.3f} min={cov['min']:.3f} p10={cov['p10']:.3f} median={cov['median']:.3f}")
    df_csv = pd.DataFrame(csv_data)
    df_csv.to_csv(f"{save_path}/run_logs.csv")

if __name__ == "__main__":
    main()