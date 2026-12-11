#!/usr/bin/env bash
# DB 복원 실측(RTO·RPO). 컨트롤 노드에서 실행. 운영 DB는 건드리지 않고 새 CNPG 클러스터에 복원한다.
# RPO: "장애 시각"에 운영 DB에 있던 제출 수 - 마지막 백업에 들어 있던 제출 수, 그리고 마지막 백업 이후 경과 시간
# RTO: 새 DB 클러스터 생성 시작 → 복원 완료·행 수 확인까지
set -euo pipefail
NS=judge
now() { date -u +%Y-%m-%dT%H:%M:%SZ; }
psql_prod() { kubectl -n $NS exec judge-db-1 -c postgres -- psql -U postgres -d judge -At -c "$1"; }

T_FAIL=$(now)
PROD_COUNT=$(psql_prod "SELECT count(*) FROM submissions")
LAST=$(kubectl -n $NS get jobs -l app!=x -o jsonpath='{range .items[?(@.status.succeeded==1)]}{.status.completionTime} {.metadata.name}{"\n"}{end}' | grep db-backup | sort | tail -1)
echo "fail_at=$T_FAIL prod_rows=$PROD_COUNT last_backup_job=$LAST"

T0=$(date +%s); echo "rto_start=$(now)"
cat <<YAML | kubectl apply -f - >/dev/null
apiVersion: postgresql.cnpg.io/v1
kind: Cluster
metadata: { name: judge-db-restore, namespace: $NS }
spec:
  instances: 1
  imageName: ghcr.io/cloudnative-pg/postgresql:17.6
  storage: { storageClass: local-path, size: 3Gi }
  bootstrap: { initdb: { database: judge, owner: judge } }
  resources: { requests: { cpu: 100m, memory: 256Mi }, limits: { memory: 512Mi } }
YAML
kubectl -n $NS wait --for=condition=Ready cluster/judge-db-restore --timeout=600s >/dev/null
echo "db_ready=$(now) (+$(( $(date +%s) - T0 ))s)"

# 백업 PVC를 붙인 복원 파드로 최신 덤프를 새 DB에 넣는다
cat <<YAML | kubectl apply -f - >/dev/null
apiVersion: v1
kind: Pod
metadata: { name: db-restore, namespace: $NS, labels: { app: db-backup } }
spec:
  restartPolicy: Never
  containers:
    - name: restore
      image: ghcr.io/cloudnative-pg/postgresql:17.6
      command: ["/bin/bash", "-c"]
      args:
        - |
          set -euo pipefail
          f=\$(ls -1t /backup/*.dump | head -1); echo "dump=\$(basename \$f)"
          pg_restore --no-owner --role=judge -d "\$DATABASE_URL" "\$f"
          psql "\$DATABASE_URL" -At -c "SELECT 'restored_rows='||count(*)||' max_created='||max(created_at) FROM submissions"
      env:
        - name: DATABASE_URL
          valueFrom: { secretKeyRef: { name: judge-db-restore-app, key: uri } }
      volumeMounts: [{ name: backup, mountPath: /backup, readOnly: true }]
  volumes: [{ name: backup, persistentVolumeClaim: { claimName: db-backup } }]
YAML
until kubectl -n $NS get pod db-restore -o jsonpath='{.status.phase}' | grep -qE 'Succeeded|Failed'; do sleep 2; done
kubectl -n $NS logs db-restore
echo "rto_end=$(now) rto_seconds=$(( $(date +%s) - T0 ))"
