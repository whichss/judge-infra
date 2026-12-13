# Terraform plan 결과(terraform show -json) 정책.
# 사용: terraform plan -out=tfplan && terraform show -json tfplan > plan.json && conftest test -p policy/plan plan.json
# plan.json에는 변수 값이 들어 있으므로 저장소에 남기지 않는다(.gitignore).
package plan

import rego.v1

changes contains rc if {
	some rc in input.resource_changes
	not "no-op" in rc.change.actions
}

clusters contains rc if {
	some rc in input.resource_changes
	rc.type == "cloudstack_kubernetes_cluster"
}

after(rc) := rc.change.after

# 1) 학생 한도: control + worker 노드의 vCPU 합이 8을 넘지 않는다 (Medium = 2 vCPU)
deny contains msg if {
	some rc in clusters
	a := after(rc)
	a != null
	total := (a.size + a.control_nodes_size) * 2
	total > 8
	msg := sprintf("%s: 노드 %d대 × 2 vCPU = %d vCPU, 한도 8 vCPU 초과", [rc.address, a.size + a.control_nodes_size, total])
}

# 2) 인스턴스 크기 상한: Medium만 허용
deny contains msg if {
	some rc in clusters
	a := after(rc)
	a != null
	a.service_offering != "Medium"
	msg := sprintf("%s: service_offering %v 금지 (Medium만 허용)", [rc.address, a.service_offering])
}

# 3) 노드 디스크 상한: 40GB 이하 (스토리지 한도 120GiB 안에서 노드 4대 이상 버티게)
deny contains msg if {
	some rc in clusters
	a := after(rc)
	a != null
	a.noderootdisksize > 40
	msg := sprintf("%s: noderootdisksize %dGB, 상한 40GB 초과", [rc.address, a.noderootdisksize])
}

# 4) 필수 표시: 클러스터 이름은 judge- 로 시작하고 description이 있어야 한다
deny contains msg if {
	some rc in clusters
	a := after(rc)
	a != null
	not startswith(a.name, "judge-")
	msg := sprintf("%s: 이름은 judge- 로 시작해야 한다 (%v)", [rc.address, a.name])
}

deny contains msg if {
	some rc in clusters
	a := after(rc)
	a != null
	object.get(a, "description", "") == ""
	msg := sprintf("%s: description이 없다", [rc.address])
}

# 5) 클러스터를 지우는 plan은 막고 사람이 따로 판단한다 (destroy는 사람이 직접 실행)
deny contains msg if {
	some rc in clusters
	"delete" in rc.change.actions
	msg := sprintf("%s: 클러스터 삭제·재생성이 포함된 plan (사람이 직접 destroy로 처리)", [rc.address])
}
