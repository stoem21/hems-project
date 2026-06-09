"""Optimized test_no_eta4 — key changes:
1. Pre-filter customer DataFrames once into a dict (avoid repeated .iloc per task)
2. Single Pool per checkpoint (not per size), state_dict loaded once via initializer
3. torch.no_grad() during inference
4. Lighter TaskArgs (no longer carries full Checkpoint; worker already has weights)
"""

from multiprocessing import Pool
from dataclasses import dataclass
from typing import Dict
from pathlib import Path
import pandas as pd
import torch
import csv
import os

from tianshou.data import Collector

# Project env module
from hems_env import HEMSEnv, BatterySpec, ForecastConfig, ForecastErrorConfig, TimeFeatureConfig
from train_new_reward2 import build_policy


# ─────────────────────────── dataclasses ───────────────────────────

@dataclass(frozen=True)
class ErrorVariant:
    tag: str               # "noise", "bias_p", "bias_n", "drift_p", "drift_n"
    error_type: str        # "noise"|"bias"|"drift"
    bias_sign: int = +1
    drift_sign: int = +1

@dataclass(frozen=True)
class Checkpoint:
    tag: str
    path: str
    horizon_hours: int  # 8,16
    style: str          # point,interval
    alg: str            # TD3,SAC,DDPG,(PPO)

@dataclass(frozen=True)
class TaskArgs:
    """Lightweight args passed to each worker task.
    Heavy objects (state_dict, customer DFs) live in worker globals."""
    err: ErrorVariant
    size: float
    cust_id: int


# ─────────────────────── worker globals & init ─────────────────────

_W: Dict = {}   # worker-local globals set by initializer


def _init_worker(cust_dfs: Dict[int, pd.DataFrame],
                 state_dict: dict,
                 alg: str,
                 horizon_hours: int,
                 style: str,
                 device: str):
    """Run once per worker process — stores shared data in _W."""
    _W["cust_dfs"] = cust_dfs
    _W["state_dict"] = state_dict
    _W["alg"] = alg
    _W["horizon_hours"] = horizon_hours
    _W["style"] = style
    _W["device"] = device

    # Build a dummy env to get the right obs/act dims for policy construction.
    # Use the first customer df available.
    first_cid = next(iter(cust_dfs))
    first_df = cust_dfs[first_cid]
    dummy_env = _build_env(first_df, {
        "horizon_hours": horizon_hours,
        "style": style,
        "error": True,
        "error_type": "noise",
        "error_size": 0.0,
        "bias_sign": +1,
        "drift_sign": +1,
    }, cust_id=first_cid)
    policy, _ = build_policy(dummy_env, alg, device=device)
    policy.load_state_dict(state_dict)
    policy.eval()
    _W["policy"] = policy


# ─────────────────────────── env builder ───────────────────────────

def _build_env(df_use, cfg, cust_id):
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
        horizon_hours=cfg['horizon_hours'],
        include_pv=True,
        include_load=True,
        style=cfg['style'],
        interval_pct=0.10,
    )
    ferr = ForecastErrorConfig(
        enabled=cfg['error'],
        random=False,
        error_types=(cfg['error_type'],),
        pv_error_pct=cfg['error_size'],
        load_error_pct=cfg['error_size'],
        bias_sign=cfg['bias_sign'],
        drift_sign=cfg['drift_sign'],
        noise_clip=0.50,
    )
    tfeat = TimeFeatureConfig(
        include_doy=False,
        include_tod=True,
        include_dow=True,
    )

    return HEMSEnv(
        df=df_use,
        episode_len_steps=len(df_use) - ((cfg['horizon_hours'] * 2) + 1),
        action_type="continuous",
        discrete_bins=3,
        allow_grid_charge=True,
        random_start=False,
        start_index=0,
        init_soc=0,
        log_enabled=False,
        battery_spec=battery,
        forecast_cfg=forecast_cfg,
        forecast_err_cfg=ferr,
        time_feature_cfg=tfeat,
        customer_id=cust_id,
        reward_mode='cost',
        seed=42,
    )


# ─────────────────────────── worker task ───────────────────────────

def task(task_args: TaskArgs):
    """Run a single (error, size, customer) evaluation.
    Policy + customer DFs come from worker-global _W (set once per Pool)."""
    cfg = {
        "horizon_hours": _W["horizon_hours"],
        "style": _W["style"],
        "error": True,
        "error_type": task_args.err.error_type,
        "error_size": task_args.size / 100,
        "bias_sign": task_args.err.bias_sign,
        "drift_sign": task_args.err.drift_sign,
    }

    cust_df = _W["cust_dfs"][task_args.cust_id]
    env = _build_env(cust_df, cfg, cust_id=task_args.cust_id)

    policy = _W["policy"]
    test_collector = Collector(policy, env)

    with torch.no_grad():
        result = test_collector.collect(n_episode=1, reset_before_collect=True)

    return {
        "result": result,
        "customer_id": task_args.cust_id,
    }


# ─────────────────────────── main ──────────────────────────────────

if __name__ == "__main__":
    import json
    with open('test_clus_samp.json','rb') as f:
        data = json.load(f)
    cust_list = [
        x
        for k,v in data.items()
        for x in v
    ]

    # ── 1. Pre-filter customer DataFrames ONCE ──
    print("Loading & pre-filtering test data …")
    full_test_df = pd.read_csv('test_dataset.csv')
    full_test_df = full_test_df.drop(full_test_df.columns[0], axis=1)

    cust_dfs: Dict[int, pd.DataFrame] = {}
    for cid in cust_list:
        cdf = full_test_df[full_test_df['customer_id'] == cid]
        cust_dfs[cid] = cdf.iloc[35088:].reset_index(drop=True)
    # free the full frame — workers only need per-customer slices
    del full_test_df

    # ── 2. Configs ──
    type_obs = "interval"
    main_path = f'/Users/saridt./mitlab/energy3/checkpoints_{type_obs}100'
    folders = [x for x in Path(main_path).iterdir() if x.is_dir()]
    f_name = [f.name for f in folders]
    chkp_list = []
    for f in f_name:
        if 'DDPG' in f:
            cp = Checkpoint(f,f"{main_path}/{f}/best.pt",16,type_obs,"DDPG")
        elif 'SAC' in f:
            cp = Checkpoint(f,f"{main_path}/{f}/best.pt",16,type_obs,"SAC")
        elif 'TD3' in f:
            cp = Checkpoint(f,f"{main_path}/{f}/best.pt",16,type_obs,"TD3")
        else:
            raise ValueError("not found alg")
        chkp_list.append(cp)

    errors = [
        ErrorVariant("noise",   "noise", +1, +1),
        ErrorVariant("bias_p",  "bias",  +1, +1),
        ErrorVariant("bias_n",  "bias",  -1, +1),
        ErrorVariant("drift_p", "drift", +1, +1),
        ErrorVariant("drift_n", "drift", +1, -1),
    ]

    sizes = [
        0,
        5.0,
        10.0,
        15.0,
        20.0
    ]

    device = "cpu"

    # ── 3. Loop: one Pool per checkpoint ──
    for chkp in chkp_list:
        print(f"\n{'='*50}")
        print(f"Checkpoint: {chkp.tag}")
        print(f"{'='*50}")

        # Load weights ONCE per checkpoint (in main process)
        loaded_data = torch.load(chkp.path, map_location="cpu")
        state_dict = loaded_data["policy"]

        # Create Pool ONCE per checkpoint — each worker builds the
        # policy once in _init_worker and reuses it across all (err, size) combos.
        with Pool(
            initializer=_init_worker,
            initargs=(cust_dfs, state_dict, chkp.alg,
                      chkp.horizon_hours, chkp.style, device),
        ) as pool:

            for err in errors:
                print(f"  error: {err.tag}")
                for size in sizes:
                    # ── skip logic (unchanged) ──
                    if size == 0 and err.tag != 'noise':
                        continue

                    print(f"    size {size}")

                    # Build lightweight task list (no checkpoint / no df inside)
                    task_list = [
                        TaskArgs(err, size, cid)
                        for cid in cust_list
                    ]
                    results = pool.map(task, task_list)

                    # ── write CSV (unchanged) ──
                    out_dir = f"log_new_samp_interval/{chkp.tag}/{err.tag}"
                    os.makedirs(out_dir, exist_ok=True)
                    csv_path = f"{out_dir}/{size}.csv"
                    with open(csv_path, 'w', newline='', encoding='utf-8') as file:
                        writer = csv.writer(file)
                        writer.writerow(['customer_id', 'cost'])
                        summ = 0.0
                        for res in results:
                            writer.writerow([res['customer_id'],
                                             res['result'].returns_stat.mean])
                            summ += res['result'].returns_stat.mean
                        print(f"    mean cost = {summ / len(task_list):.4f}")
