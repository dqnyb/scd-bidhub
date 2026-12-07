#!/bin/sh
set -e
cd "$(dirname "$0")"
if [ "$(docker info --format '{{.Swarm.LocalNodeState}}')" != "active" ]; then
  docker swarm init
fi
docker build -t bidhub/auction-api:1.0 auction-api
docker build -t bidhub/auction-worker:1.0 auction-worker
docker stack deploy -c docker-stack.yml bidhub
