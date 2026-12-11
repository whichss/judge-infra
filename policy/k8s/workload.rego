# 쿠버네티스 정책: helm template 결과(Deployment·StatefulSet·CronJob)를 검사한다.
package main

import rego.v1

pod_spec := input.spec.template.spec if input.kind in {"Deployment", "StatefulSet"}

pod_spec := input.spec.jobTemplate.spec.template.spec if input.kind == "CronJob"

containers contains c if {
	some c in pod_spec.containers
}

containers contains c if {
	some c in pod_spec.initContainers
}

# 1) :latest 태그나 태그 없는 이미지 금지 (재현성)
deny contains msg if {
	some c in containers
	not contains(c.image, ":")
	msg := sprintf("%s/%s: 이미지 태그가 없다 (%s)", [input.metadata.name, c.name, c.image])
}

deny contains msg if {
	some c in containers
	endswith(c.image, ":latest")
	msg := sprintf("%s/%s: latest 태그 금지", [input.metadata.name, c.name])
}

# 2) 메모리 limit 필수 (노드 하나에 몰려도 다른 파드를 죽이지 않게)
deny contains msg if {
	some c in containers
	not c.resources.limits.memory
	msg := sprintf("%s/%s: memory limit이 없다", [input.metadata.name, c.name])
}

# 3) privileged는 go-judge 샌드박스만, 그리고 127.0.0.1에만 열 때만 허용
deny contains msg if {
	some c in containers
	c.securityContext.privileged
	not c.name == "go-judge"
	msg := sprintf("%s/%s: privileged는 go-judge만 허용", [input.metadata.name, c.name])
}

deny contains msg if {
	some c in containers
	c.name == "go-judge"
	not "-http-addr=127.0.0.1:5050" in c.args
	msg := sprintf("%s/go-judge: 127.0.0.1에만 열어야 한다", [input.metadata.name])
}

# 4) 서비스 계정 토큰 자동 마운트 금지 (앱은 API 서버를 부르지 않는다)
deny contains msg if {
	pod_spec
	not pod_spec.automountServiceAccountToken == false
	msg := sprintf("%s: automountServiceAccountToken: false가 아니다", [input.metadata.name])
}
