#!/bin/bash
# Corre el cálculo de superficies en un nodo de cómputo del NLHPC.
#
#   cd ~/superficies-clasificacion-v03
#   mkdir -p ~/logs
#   sbatch slurm/superficies.sbatch                 # todas las etapas
#   ETAPA=calcular METODO=hmm sbatch slurm/superficies.sbatch
#
#SBATCH -J superficies_v03
#SBATCH -p main
#SBATCH -n 1
#SBATCH -c 4
#SBATCH --mem=32GB
#SBATCH -t 02:00:00
#SBATCH -o /home/%u/logs/%x_%j.out
#SBATCH -e /home/%u/logs/%x_%j.err

set -euo pipefail

REPO="${REPO:-${SLURM_SUBMIT_DIR:-$(pwd)}}"
PYTHON="${PYTHON:-${HOME}/.conda/envs/superficies/bin/python}"
ETAPA="${ETAPA:-todo}"
PROCESOS="${PROCESOS:-${SLURM_CPUS_PER_TASK:-4}}"

args=("${ETAPA}" --procesos "${PROCESOS}")
if [[ -n "${METODO:-}" ]]; then
  args+=(--metodo "${METODO}")
fi
if [[ -n "${CONFIG:-}" ]]; then
  args+=(--config "${CONFIG}")
fi

echo "Repo:    ${REPO}"
echo "Python:  ${PYTHON}"
echo "Etapa:   ${ETAPA} ${METODO:+(metodo ${METODO})}"
echo "Job id:  ${SLURM_JOB_ID:-local}"

cd "${REPO}"
export OMP_NUM_THREADS=1
"${PYTHON}" -m superficies "${args[@]}"
