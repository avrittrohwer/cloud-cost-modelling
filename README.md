# Cloud Cost Modelling

This repo contains some [marimo](https://docs.marimo.io/) interactive python notebooks that aim to
model cloud infrastructure pricing questions.

- Comparing Cloudrun and GKE: [./gcp-cloudrun-gke-cost-analysis](./gcp-cloudrun-gke-cost-analysis):

   This notebook attempts to model cost comparisons between different ways of running CiviForm
   tenants in GCP.  In all scenarios, it is assumed that all tenants use the same amount of compute
   resources: 2 servers each consuming 2 vCPUs and 8 GiB memory each
   (https://docs.civiform.us/it-manual/infrastructure-requirements).

   It models the following scenarios:

   1. Cloudrun
   2. GKE with each tenant getting its own cluster
   3. GKE with all tenants sharing the same cluster
   4. GKE with tenants evenly distributed between 5 regional clusters

   Within each GKE scenario, it models:

   1. GKE autopilot
   2. GKE standard with each civiform server running on a separate GKE node
   3. GKE standard with civiform servers from different tenants sharing GKE nodes

   The notebook attempts to select the most cost-optimal GKE node types based on the scenario.

- Comparing AWS ECS and GCP Cloudrun: [./gcp-cloudrun-gke-cost-analysis](./gcp-cloudrun-gke-cost-analysis)

   This notebook attempts to model the cost of running a single CiviForm tenant in AWS ECS and GCP
   Cloudrun. It models the tenant having a staging environment and production environment.


## Developing

The notebook utilizes marimo's inline dependencies feature which is powered by uv, so you either
need uv installed or make sure all the dependencies are installed in the python environment some
other way.

I installed uv following https://docs.astral.sh/uv/reference/installer/. In each directory I added
a pyproject.toml file with the latest marimo version:

```
[project]
name = "<dir>"
version = "1"
readme = "../README.md"
requires-python = ">=3.13"
dependencies = [
    "marimo>=0.14.12",
]
```

To launch the notebook to edit in browser, cd to the notebook directory and run:

`uv run marimo edit --sandbox notebook.py`
