# Terraform 정책: 클라우드 자원이 학생 한도와 저장소 규칙 안에 있는지 본다.
# conftest test --combine 으로 폴더의 .tf 파일을 한꺼번에 읽는다.
package main

import rego.v1

variables[name] := v if {
	some f in input
	some name, vs in f.contents.variable
	v := vs[0]
}

clusters contains c if {
	some f in input
	some _, cs in f.contents.resource.cloudstack_kubernetes_cluster
	c := cs[0]
}

# 1) 노드 오퍼링은 Medium(2 vCPU / 4GiB)만. 한도 8 vCPU = Medium 4대.
deny contains msg if {
	variables.service_offering_name.default != "Medium"
	msg := sprintf("service_offering_name 기본값은 Medium이어야 한다 (현재 %v)", [variables.service_offering_name.default])
}

# 2) 워커 수 변수에는 검사 규칙(validation)이 있어야 하고, 기본값은 3 이하
deny contains msg if {
	not variables.worker_size.validation
	msg := "worker_size 변수에 validation이 없다"
}

deny contains msg if {
	variables.worker_size.default > 3
	msg := sprintf("worker_size 기본값 %v: control 1 + worker 3이 한도(8 vCPU)다", [variables.worker_size.default])
}

# 3) 키 변수는 sensitive로 둔다 (plan 출력에 값이 찍히지 않게)
deny contains msg if {
	some name in ["api_key", "secret_key"]
	v := variables[name]
	not v.sensitive
	msg := sprintf("%s 변수는 sensitive = true 여야 한다", [name])
}

# 4) 클러스터에는 설명을 붙여 콘솔에서 누가 만든 자원인지 알 수 있게 한다.
deny contains msg if {
	some c in clusters
	not c.description
	msg := "cloudstack_kubernetes_cluster에 description이 없다"
}
