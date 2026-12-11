# 일부러 정책을 어기는 예시 (apply 하지 않는다)
variable "service_offering_name" { default = "Large" }
variable "api_key" { type = string }
variable "worker_size" { default = 9 }
resource "cloudstack_kubernetes_cluster" "k8s" {
  name = "bad"
}
