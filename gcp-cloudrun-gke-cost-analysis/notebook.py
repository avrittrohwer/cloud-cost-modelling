# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "altair==5.5.0",
#     "marimo",
#     "pandas==2.3.1",
#     "pyarrow==21.0.0",
#     "ruff==0.12.4",
# ]
# ///

import marimo

__generated_with = "0.18.4"
app = marimo.App(width="columns")


@app.cell(column=0)
def _():
    import marimo as mo
    import pandas as pd
    import math
    return math, mo, pd


@app.cell
def _(mo):
    mo.md(r"""
    # CiviForm Saas cost modelling

    This notebook attempts to model cost comparisons between different ways of implementing CiviForm Saas in GCP.  In all scenarios, it is assumed that all tenants use the same amount of compute resources: 2 servers each consuming 2 vCPUs and 8 GiB memory each (https://docs.civiform.us/it-manual/infrastructure-requirements).

    It models the following scenarios:

    1. Cloudrun
    2. GKE with each tenant getting its own cluster
    3. GKE with all tenants sharing the same cluster
    4. GKE with tenants evenly distributed between 5 regional clusters

    Within each GKE scenario, it models:

    1. GKE autopilot
    2. GKE standard with each civiform server running on a separate GKE node
    3. GKE standard with civiform servers from different tenants sharing GKE nodes

    Pricing was gathered in 2025-07.

    ## Cloudrun billing

    Cloudrun offers two billing models: request based and instance based. With request based, users pay for the compute time a cloudrun instance uses while processing a request plus a per-request rate. With instance based, users pay for the compute resources used by clourun instances regardless of if they are processing requests or not. Because CiviForm runs background jobs not triggered by requests, this notebook models the instance based cost: https://cloud.google.com/run/pricing.

    ## GKE billing

    GKE has two modes: standard and autopilot.  Both modes have a cluster management fee of $0.1 per hour.  In GKE standard, users manually control the provisioned nodes (VMs). They are billed for the provisioned VMs. In GKE autopilot, GKE manages the nodes. Users specify how much CPU and memory each workload requires.  GKE bills based on the resources specified: https://cloud.google.com/kubernetes-engine/pricing.

    For CiviForm to be deployed in a highly-available mode, it needs at least 2 servers each running on a different node in different zones. For the GKE scenarios where each tenant gets their own cluster, this means each cluster will have 2 nodes each. In scenarios where tenants share a GKE cluster, civiform servers from the same tenant still need to run on different nodes, but servers from different tenants can share the same node.

    In the scenario where civiform servers run on separate GKE nodes, the VM shape with the lowest node rate is a e2 custom shape that charges 0.1230731696 USD per hour (see calculations in next column).

    Node sharing is cost-optimal because the GKE relative overhead is larger on small instances (~26%) and smaller on large instances (~7%). Additionally, each node has a cost for its boot disk. This model uses the default GKE boot disk of 100 GiB pd-standard. Disk pricing: https://cloud.google.com/compute/disks-image-pricing.
    """)
    return


@app.cell
def _(server_mem_gb_slider, server_vcpu_slider):
    num_servers_per_tenant = 2
    server_vcpu = server_vcpu_slider.value
    server_mem_gb = server_mem_gb_slider.value
    return num_servers_per_tenant, server_mem_gb, server_vcpu


@app.cell
def _(mo):
    server_vcpu_slider = mo.ui.slider(
        start=1,
        stop=8,
        value=2,
        show_value=True,
        label="Per-server vCPU",
    )
    server_vcpu_slider
    return (server_vcpu_slider,)


@app.cell
def _(mo):
    server_mem_gb_slider = mo.ui.slider(
        start=2,
        stop=16,
        value=8,
        show_value=True,
        label="Per-server mem GiB",
    )
    server_mem_gb_slider
    return (server_mem_gb_slider,)


@app.cell
def _(max_tenants, mo):
    x_axis_slider = mo.ui.slider(
        start=1,
        stop=max_tenants,
        value=max_tenants,
        show_value=True,
        label="Num tenants shown",
    )
    x_axis_slider
    return (x_axis_slider,)


@app.cell
def _(absolute_costs, alt, math, mo, x_axis_slider):
    mo.ui.altair_chart(
        alt.Chart(
            absolute_costs.melt(
                "num_tenants", var_name="scenerio", value_name="cost_per_year_usd"
            )
        )
        .mark_line(point={"filled": True})
        .encode(
            x=alt.X("num_tenants").scale(domain=(1, x_axis_slider.value)),
            y=alt.Y("cost_per_year_usd").scale(
                domain=(
                    0,
                    math.floor(absolute_costs.iloc[x_axis_slider.value - 1].max())
                    + 500,
                )
            ),
            color=alt.Color("scenerio").legend(orient="right", labelLimit=0),
        )
        .properties(
            title="Cost model of CiviForm server container compute costs per year"
        )
    )
    return


@app.cell
def _(absolute_costs, alt, mo, x_axis_slider):
    costs_per_tenant = absolute_costs.copy()
    costs_per_tenant.iloc[:, 1:] = costs_per_tenant.iloc[:, 1:].div(
        costs_per_tenant["num_tenants"], axis=0
    )

    mo.ui.altair_chart(
        alt.Chart(
            costs_per_tenant.melt(
                "num_tenants",
                var_name="scenerio",
                value_name="cost_per_year_per_tenant_usd",
            )
        )
        .mark_line(point={"filled": True})
        .encode(
            x=alt.X("num_tenants").scale(domain=(1, x_axis_slider.value)),
            y=alt.Y("cost_per_year_per_tenant_usd").scale(
                domain=(
                    0,
                    costs_per_tenant.iloc[x_axis_slider.value - 1].max() + 500,
                )
            ),
            color=alt.Color("scenerio").legend(orient="right", labelLimit=0),
        )
        .properties(
            title="Cost model of CiviForm server container compute costs per tenant per year"
        )
    )
    return


@app.cell
def _(
    cloudrun_cost_per_year,
    gke_autopilot_cost_per_year,
    gke_standard_no_shared_nodes_cost_per_year,
    gke_standard_shared_nodes_cost_per_year,
    pd,
):
    import altair as alt

    max_tenants = 50
    absolute_costs = pd.DataFrame({"num_tenants": range(1, max_tenants + 1)})


    def apply(column_name, fn):
        """fn must take one argument: num_tenants"""
        absolute_costs[column_name] = absolute_costs.apply(
            lambda row: fn(row["num_tenants"]), axis=1
        )


    apply("cloudrun_cost", lambda nt: cloudrun_cost_per_year(nt))
    apply(
        "gke_autopilot_per_tenant_cluster_cost",
        lambda nt: gke_autopilot_cost_per_year(nt, nt),
    )
    apply(
        "gke_autopilot_1_cluster_cost",
        lambda nt: gke_autopilot_cost_per_year(nt, 1),
    )
    apply(
        "gke_autopilot_5_cluster_cost",
        lambda nt: gke_autopilot_cost_per_year(nt, 5),
    )
    apply(
        "gke_standard_per_tenant_cluster_cost",
        lambda nt: gke_standard_no_shared_nodes_cost_per_year(nt, nt),
    )
    apply(
        "gke_standard_1_cluster_1_node_per_server_cost",
        lambda nt: gke_standard_no_shared_nodes_cost_per_year(nt, 1),
    )
    apply(
        "gke_standard_5_cluster_1_node_per_server_cost",
        lambda nt: gke_standard_no_shared_nodes_cost_per_year(nt, 5),
    )
    apply(
        "gke_standard_1_cluster_shared_nodes_cost",
        lambda nt: gke_standard_shared_nodes_cost_per_year(nt, 1),
    )
    apply(
        "gke_standard_5_cluster_shared_nodes_cost",
        lambda nt: gke_standard_shared_nodes_cost_per_year(nt, 5),
    )
    return absolute_costs, alt, max_tenants


@app.cell
def _(
    best_rate_node_config,
    math,
    num_servers_per_tenant,
    server_mem_gb,
    server_vcpu,
):
    hours_in_year = 24 * 365


    def cloudrun_cost_per_year(num_tenants):
        """https://cloud.google.com/run/pricing"""

        # cloudrun rates are given in per second
        seconds_in_hour = 60 * 60

        vcpu_price_per_hour_usd = 0.00001800 * seconds_in_hour
        price_per_hour_usd = 0.00000200 * seconds_in_hour

        return (
            hours_in_year
            * num_tenants
            * num_servers_per_tenant
            * (
                (server_vcpu)
                * vcpu_price_per_hour_usd
                + (server_mem_gb) * price_per_hour_usd
            )
        )


    gke_fee_per_hour_usd = 0.1


    def gke_autopilot_cost_per_year(num_tenants, num_clusters):
        if num_clusters > num_tenants:
            num_clusters = num_tenants

        vcpu_price_per_hour_usd = 0.0445
        mem_price_per_hour_usd = 0.0049225

        return hours_in_year * (
            (num_clusters * gke_fee_per_hour_usd)
            + (
                num_tenants
                * num_servers_per_tenant
                * (
                    server_vcpu * vcpu_price_per_hour_usd
                    + server_mem_gb * mem_price_per_hour_usd
                )
            )
        )


    def node_disk_rate_per_hour():
        """https://cloud.google.com/compute/disks-image-pricing."""

        # Model the GKE default 100GB standard-pd disk per node.
        return 100 * 0.0000548


    def gke_standard_no_shared_nodes_cost_per_year(num_tenants, num_clusters):
        """https://cloud.google.com/kubernetes-engine/pricing"""

        if num_clusters > num_tenants:
            num_clusters = num_tenants

        # If there are multiple GKE clusters, we assume a uniform distribution of tenants per cluster.
        #
        # If tenants don't evenly divide into clusters, some clusters will have one extra tenant.
        if num_clusters > 1:
            tenants_per_cluster = math.floor(num_tenants / num_clusters)
            clusters_with_extra_tenant = num_tenants % num_clusters
            clusters_without_extra_tenant = (
                num_clusters - clusters_with_extra_tenant
            )
            return (
                clusters_with_extra_tenant
                * gke_standard_no_shared_nodes_cost_per_year(
                    tenants_per_cluster + 1, 1
                )
                + clusters_without_extra_tenant
                * gke_standard_no_shared_nodes_cost_per_year(
                    tenants_per_cluster, 1
                )
            )

        # Now we can just model the 1 shared cluster case.
        num_nodes = num_tenants * num_servers_per_tenant

        # This will be 1 VM with custom e2 shape.
        node_config = best_rate_node_config(1)
        type, vm_details = node_config.popitem()
        vm_rate = vm_details["vm_rate_per_hour_usd"]

        return hours_in_year * (
            gke_fee_per_hour_usd
            + (num_nodes * (vm_rate + node_disk_rate_per_hour()))
        )


    def gke_standard_shared_nodes_cost_per_year(num_tenants, num_clusters):
        """https://cloud.google.com/kubernetes-engine/pricing"""

        if num_clusters > num_tenants:
            num_clusters = num_tenants

        # If there are multiple GKE clusters, we assume a uniform distribution of tenants per cluster.
        #
        # If tenants don't evenly divide into clusters, some clusters will have one extra tenant.
        if num_clusters > 1:
            tenants_per_cluster = math.floor(num_tenants / num_clusters)
            clusters_with_extra_tenant = num_tenants % num_clusters
            clusters_without_extra_tenant = (
                num_clusters - clusters_with_extra_tenant
            )
            return (
                clusters_with_extra_tenant
                * gke_standard_shared_nodes_cost_per_year(
                    tenants_per_cluster + 1, 1
                )
                + clusters_without_extra_tenant
                * gke_standard_shared_nodes_cost_per_year(tenants_per_cluster, 1)
            )

        # Now we can just model the 1 shared cluster case.
        #
        # Model a highly-available civiform deployment by finding the
        # best node config for 1 server per tenant then duplicating it by
        # the number of servers per tenant. This simulates every server per
        # tenant running in a distinct zones.
        best_node_configs = best_rate_node_config(num_tenants)

        per_zone_rate = 0
        for config in best_node_configs.values():
            per_zone_rate = per_zone_rate + (
                config["num_nodes"]
                * (config["vm_rate_per_hour_usd"] + node_disk_rate_per_hour())
            )

        return hours_in_year * (
            gke_fee_per_hour_usd + (num_servers_per_tenant * per_zone_rate)
        )
    return (
        cloudrun_cost_per_year,
        gke_autopilot_cost_per_year,
        gke_standard_no_shared_nodes_cost_per_year,
        gke_standard_shared_nodes_cost_per_year,
    )


@app.cell(column=1)
def _(mo):
    mo.md(r"""
    # Lowest cost-per-civiform-server on GKE standard

    ## GKE overhead

    With a standard GKE cluster, we manage the worker VMs (GKE nodes) that are available for running workloads. GKE runs GKE-managed workloads on each node, reserving CPU and memory on each node for the workloads: https://cloud.google.com/kubernetes-engine/docs/concepts/plan-node-sizes#resource_reservations.

    To provide civiform server with 2 vCPU and 8GiB of memory and accommodate the GKE overhead, we need a VM with minimum 2.0703125 vCPU (rounds up to 4 because only powers of 2 are allowed for vCPU value) and 10.109375 GiB memory (rounds up to 10,496 MiB): `<vm-family>-custom-4-10496`.

    ## GCE VM billing

    VMs have standard sizes and custom sizes.  Custom sizes allow for more control over cpu and memory and are billed at a 5% premium over standard sizes: https://cloud.google.com/compute/docs/general-purpose-machines#custom_machine_types.  vCPU must be a power of 2 and memory must be a multiple of 256 MiB.

    Some VM families have automatic sustained use discounts.  This means they get a discounted rate based on how much of the month the VM was provisioned for. So, for this modelling, the maximum sustained use discount rates come into play.  https://cloud.google.com/compute/docs/sustained-use-discounts#eligible_resources_and_discount_percentages.
    """)
    return


@app.cell
def _(mo):
    vm_rate_slider = mo.ui.slider(
        start=1,
        stop=200,
        value=1,
        show_value=True,
        label="Show VM config with lowest cost-per-civiform-server for this number of civiform servers",
    )
    vm_rate_slider
    return (vm_rate_slider,)


@app.cell
def _(best_rate_node_config, vm_rate_slider):
    best_rate_node_config(vm_rate_slider.value)
    return


@app.cell
def _(vm_rates):
    def best_rate_node_config(civiform_servers):
        """Returns a list of VM configurations that gives the lowest cost-per-civiform-server rate.

        Uses a greedy-style algorithm by finding the VM type with the lowest cost-per-civiform-server
        that can fit up to civiform_servers, 'schedules' the max number of civiform servers the VM supports,
        then recursing with the remaining number of civiform servers.
        """
        def recursive_best_rate_node_config(servers, config):
            if servers == 0:
                return config

            best = (
                vm_rates.query(f"max_civiform_servers <= {servers}")
                .sort_values("price_per_server")
                .iloc[0]
                .to_dict()
            )
            type = best["type"]
            scheduled = min(best["max_civiform_servers"], servers)

            if type in config:
                config[type]["num_nodes"] = config[type]["num_nodes"] + 1
                config[type]["num_civiform_servers"] = config[type]["num_civiform_servers"] + scheduled
            else:
                config[type] = {
                    "num_nodes": 1,
                    "num_civiform_servers": scheduled,
                    "vm_rate_per_hour_usd": best["price_per_hour_usd"]
                }

            left = servers-scheduled
            return recursive_best_rate_node_config(left, config)

        return recursive_best_rate_node_config(civiform_servers, {})
    return (best_rate_node_config,)


@app.cell
def _(mo, vm_rates):
    mo.ui.table(
        data=vm_rates.sort_values(
            ["price_per_server"]
        ).reset_index(drop=True),
        page_size=50,
    )
    return


@app.cell
def _(gke_usable_resources, math, pd, server_mem_gb, server_vcpu):
    class VMRate:
        def __init__(self, cpu, mem, sustained_use_max_discount):
            self.cpu = cpu
            self.mem = mem
            self.sustained_use_max_discount = sustained_use_max_discount


    vm_rates = {
        "e2": VMRate(0.02181159, 0.00292353, 0),
        "n1": VMRate(0.031611, 0.004237, 0.3),
        "n2": VMRate(0.031611, 0.004237, 0.2),
        "n2d": VMRate(0.027502, 0.003686, 0.2),
    }


    def standard_rate(vm_rate, vm_cpu, vm_memory_GiB):
        return (vm_cpu * vm_rate.cpu + vm_memory_GiB * vm_rate.mem) * (
            1 - vm_rate.sustained_use_max_discount
        )


    def custom_rate(vm_rate, vm_cpu, vm_memory_GiB):
        # custom machine types have a 5% price premium:
        # https://cloud.google.com/compute/docs/general-purpose-machines#custom_machine_types
        return standard_rate(vm_rate, vm_cpu, vm_memory_GiB) * 1.05


    def max_civiform_servers(vm_vcpu, vm_mem_GiB):
        r = gke_usable_resources(vm_vcpu, vm_mem_GiB)
        return min(
            math.floor(r["usable_cpu"] / server_vcpu),
            math.floor(r["usable_memory_gib"] / server_mem_gb),
        )


    def e2_vms():
        def o(r):
            cpu = r[0]
            mem = r[1]
            price = standard_rate(vm_rates["e2"], cpu, mem)
            max_servers = max_civiform_servers(cpu, mem)
            price_per_server = (
                float("inf") if max_servers == 0 else price / max_servers
            )
            return {
                "type": f"e2-standard-{cpu}",
                "vcpu": cpu,
                "mem_GiB": mem,
                "price_per_hour_usd": price,
                "max_civiform_servers": max_servers,
                "price_per_server": price_per_server,
            }

        return [o(r) for r in [(2, 8), (4, 16), (8, 32), (16, 64), (32, 128)]]


    def n1_vms():
        def o(r):
            cpu = r[0]
            mem = r[1]
            price = standard_rate(vm_rates["n1"], cpu, mem)
            max_servers = max_civiform_servers(cpu, mem)
            price_per_server = (
                float("inf") if max_servers == 0 else price / max_servers
            )
            return {
                "type": f"n1-standard-{cpu}",
                "vcpu": cpu,
                "mem_GiB": mem,
                "price_per_hour_usd": price,
                "max_civiform_servers": max_servers,
                "price_per_server": price_per_server,
            }

        return [
            o(r)
            for r in [
                (1, 3.75),
                (2, 7.5),
                (4, 15),
                (8, 30),
                (16, 60),
                (32, 120),
                (64, 240),
                (96, 360),
            ]
        ]


    def n2_vms():
        def o(r):
            cpu = r[0]
            mem = r[1]
            price = standard_rate(vm_rates["n2"], cpu, mem)
            max_servers = max_civiform_servers(cpu, mem)
            price_per_server = (
                float("inf") if max_servers == 0 else price / max_servers
            )
            return {
                "type": f"n2-standard-{cpu}",
                "vcpu": cpu,
                "mem_GiB": mem,
                "price_per_hour_usd": price,
                "max_civiform_servers": max_servers,
                "price_per_server": price_per_server,
            }

        return [
            o(r)
            for r in [
                (2, 8),
                (4, 16),
                (8, 32),
                (16, 64),
                (32, 128),
                (48, 192),
                (64, 256),
                (80, 320),
                (96, 384),
                (128, 512),
                (224, 896),
            ]
        ]


    def n2d_vms():
        def o(r):
            cpu = r[0]
            mem = r[1]
            price = standard_rate(vm_rates["n2d"], cpu, mem)
            max_servers = max_civiform_servers(cpu, mem)
            price_per_server = (
                float("inf") if max_servers == 0 else price / max_servers
            )
            return {
                "type": f"n2d-standard-{cpu}",
                "vcpu": cpu,
                "mem_GiB": mem,
                "price_per_hour_usd": price,
                "max_civiform_servers": max_servers,
                "price_per_server": price_per_server,
            }

        return [o(r) for r in [(2, 8), (4, 16), (8, 32), (16, 64), (32, 128)]]


    def min_custom_vms():
        cpu = 4
        mem = 10_496 / 1024

        def o(f):
            price = custom_rate(vm_rates[f], cpu, mem)
            max_servers = max_civiform_servers(cpu, mem)
            price_per_server = (
                float("inf") if max_servers == 0 else price / max_servers
            )
            return {
                "type": f"{f}-custom-{10496}",
                "vcpu": cpu,
                "mem_GiB": mem,
                "price_per_hour_usd": price,
                "max_civiform_servers": max_servers,
                "price_per_server": price_per_server,
            }

        return [o(f) for f in ["e2", "n1", "n2", "n2d"]]


    vm_rates = pd.DataFrame(
        e2_vms() + n1_vms() + n2_vms() + n2d_vms() + min_custom_vms()
    )
    return (vm_rates,)


@app.cell(column=2)
def _(mo):
    mo.md(r"""
    # GKE VM reserved resources calculations

    GKE runs GKE-managed workloads on each node and reserves CPU and memory: https://cloud.google.com/kubernetes-engine/docs/concepts/plan-node-sizes#resource_reservations. To provide civiform server with 2 vCPU and 8GiB of memory and accommodate the GKE overhead, we need a VM with 4 vCPU (only powers of 2 are allowed for vCPU value) and 10,496 MiB.
    """)
    return


@app.cell
def _(workload_to_vm_size):
    workload_to_vm_size(2, 8) 
    return


@app.cell
def _(gke_usable_resources):
    gke_usable_resources(2, 8)
    return


@app.cell
def _(gke_usable_resources):
    gke_usable_resources(32, 128)
    return


@app.cell
def _():
    # These functions were written by Claude Sonnet 4.


    def gke_usable_resources(total_vcpu, total_memory_gib):
        """
        Calculate usable resources for workloads after GKE reservations.

        Args:
            total_vcpu (float): Total vCPU cores on the VM
            total_memory_gib (float): Total memory in GiB on the VM

        Returns:
            dict: Dictionary with usable CPU and memory, plus overhead info
        """
        cpu_reserved = gke_cpu_reservation(total_vcpu)
        memory_reserved = gke_memory_reservation(total_memory_gib)

        usable_cpu = total_vcpu - cpu_reserved
        usable_memory = total_memory_gib - memory_reserved

        cpu_overhead_pct = (
            (cpu_reserved / total_vcpu) * 100 if total_vcpu > 0 else 0
        )
        memory_overhead_pct = (
            (memory_reserved / total_memory_gib) * 100
            if total_memory_gib > 0
            else 0
        )

        return {
            "usable_cpu": usable_cpu,
            "usable_memory_gib": usable_memory,
            "cpu_reserved": cpu_reserved,
            "memory_reserved_gib": memory_reserved,
            "cpu_overhead_percent": cpu_overhead_pct,
            "memory_overhead_percent": memory_overhead_pct,
        }


    def workload_to_vm_size(workload_vcpu, workload_memory_gib):
        """
        Calculate minimum VM size needed for a workload considering GKE overhead.

        Args:
            workload_vcpu (float): Required vCPU for workload
            workload_memory_gib (float): Required memory in GiB for workload

        Returns:
            dict: VM sizing information including overhead details
        """
        required_cpu = find_required_cpu(workload_vcpu)
        required_memory = find_required_memory(workload_memory_gib)

        cpu_overhead = required_cpu - workload_vcpu
        memory_overhead = required_memory - workload_memory_gib

        cpu_overhead_pct = (
            (cpu_overhead / workload_vcpu) * 100 if workload_vcpu > 0 else 0
        )
        memory_overhead_pct = (
            (memory_overhead / workload_memory_gib) * 100
            if workload_memory_gib > 0
            else 0
        )

        return {
            "workload_vcpu": workload_vcpu,
            "workload_memory_gib": workload_memory_gib,
            "required_total_vcpu": required_cpu,
            "required_total_memory_gib": required_memory,
            "cpu_overhead": cpu_overhead,
            "memory_overhead_gib": memory_overhead,
            "cpu_overhead_percent": cpu_overhead_pct,
            "memory_overhead_percent": memory_overhead_pct,
        }


    def gke_cpu_reservation(total_vcpu):
        """
        Calculate GKE CPU reservation based on total vCPU cores.

        Args:
            total_vcpu (float): Total vCPU cores on the VM

        Returns:
            float: Reserved CPU cores for GKE
        """
        reservation = 0

        # 6% of the first core
        if total_vcpu >= 1:
            reservation += 0.06

        # 1% of the next core (up to 2 cores)
        if total_vcpu >= 2:
            reservation += 0.01

        # 0.5% of the next 2 cores (up to 4 cores)
        if total_vcpu >= 3:
            reservation += min(total_vcpu - 2, 2) * 0.005

        # 0.25% of any cores above 4 cores
        if total_vcpu > 4:
            reservation += (total_vcpu - 4) * 0.0025

        return reservation


    def gke_memory_reservation(total_memory_gib):
        """
        Calculate GKE memory reservation based on total memory in GiB.

        Args:
            total_memory_gib (float): Total memory in GiB on the VM

        Returns:
            float: Reserved memory in GiB for GKE (including eviction threshold)
        """
        reservation = 0

        # 255 MiB for machines with less than 1 GB
        if total_memory_gib < 1:
            return 0.249  # 255 MiB ≈ 0.249 GiB

        # 25% of the first 4GB of memory
        if total_memory_gib > 0:
            reservation += min(total_memory_gib, 4) * 0.25

        # 20% of the next 4GB of memory (up to 8GB)
        if total_memory_gib > 4:
            reservation += min(total_memory_gib - 4, 4) * 0.20

        # 10% of the next 8GB of memory (up to 16GB)
        if total_memory_gib > 8:
            reservation += min(total_memory_gib - 8, 8) * 0.10

        # 6% of the next 112GB of memory (up to 128GB)
        if total_memory_gib > 16:
            reservation += min(total_memory_gib - 16, 112) * 0.06

        # 2% of any memory above 128GB
        if total_memory_gib > 128:
            reservation += (total_memory_gib - 128) * 0.02

        # Add 100 MiB eviction threshold
        eviction_threshold = 0.09765625  # 100 MiB = 0.09765625 GiB
        reservation += eviction_threshold

        return reservation


    def find_required_cpu(workload_vcpu, precision=0.001, max_iterations=100):
        """
        Find minimum total CPU required to support a workload after GKE reservations.

        Args:
            workload_vcpu (float): Required vCPU for workload
            precision (float): Binary search precision
            max_iterations (int): Maximum search iterations

        Returns:
            float: Minimum total vCPU needed
        """
        if workload_vcpu <= 0:
            return 0

        # Binary search bounds
        low = workload_vcpu
        high = workload_vcpu + 2  # Conservative upper bound

        for _ in range(max_iterations):
            if high - low <= precision:
                break

            mid = (low + high) / 2
            reservation = gke_cpu_reservation(mid)
            available = mid - reservation

            if available >= workload_vcpu:
                high = mid
            else:
                low = mid

        return high


    def find_required_memory(
        workload_memory_gib, precision=0.001, max_iterations=100
    ):
        """
        Find minimum total memory required to support a workload after GKE reservations.

        Args:
            workload_memory_gib (float): Required memory in GiB for workload
            precision (float): Binary search precision
            max_iterations (int): Maximum search iterations

        Returns:
            float: Minimum total memory in GiB needed
        """
        if workload_memory_gib <= 0:
            return 0

        # Binary search bounds
        low = workload_memory_gib
        high = workload_memory_gib * 2  # Conservative upper bound

        for _ in range(max_iterations):
            if high - low <= precision:
                break

            mid = (low + high) / 2
            reservation = gke_memory_reservation(mid)
            available = mid - reservation

            if available >= workload_memory_gib:
                high = mid
            else:
                low = mid

        return high
    return gke_usable_resources, workload_to_vm_size


if __name__ == "__main__":
    app.run()
