variable "api_url" {
  description = "CloudStack API 엔드포인트"
  type        = string
  default     = "https://dku.kloud.zone/client/api"
}

variable "api_key" {
  description = "CloudStack API Key. 콘솔 우측 상단 프로필 > 사용자 상세 > API 키 생성"
  type        = string
  sensitive   = true
}

variable "secret_key" {
  description = "CloudStack Secret Key"
  type        = string
  sensitive   = true
}

variable "name_prefix" {
  description = "이름 접미사(학번). 클러스터 이름은 judge-<name_prefix>"
  type        = string
}

variable "zone_name" {
  description = "클러스터를 만들 존 이름"
  type        = string
  default     = "DKU"
}

variable "kubernetes_version_name" {
  description = "콘솔에 등록된 Kubernetes 버전 이름 (Calico 포함). W11과 같은 값"
  type        = string
  default     = "Kubernetes_1.32.5_with_Calico"
}

variable "service_offering_name" {
  description = "노드 컴퓨트 오퍼링. Medium = 2 vCPU / 4GiB. 모든 노드가 같은 오퍼링을 쓴다"
  type        = string
  default     = "Medium"
}

variable "worker_size" {
  description = <<-EOT
    워커 노드 수.
    A안(학생 한도 6 vCPU / 12GiB): 개발 중 1, 부하 테스트·S1 때 2 (control 1 + worker 2 = Medium 3대로 한도를 다 쓴다).
    증설이 승인되면 고른 안의 worker 수로 바꾼다.
  EOT
  type        = number
  default     = 1

  validation {
    condition     = var.worker_size >= 1
    error_message = "worker_size 는 1 이상이어야 한다."
  }
}

variable "control_nodes_size" {
  description = "컨트롤 노드 수. A안은 1. 증설 후 C+안이면 3을 시도한다(지원 여부는 콘솔에서 확인)"
  type        = number
  default     = 1
}

variable "shared_network_id" {
  description = "클러스터를 올릴 Shared Network 의 ID. 비우면 격리망이 새로 만들어져 클러스터가 Starting 에서 멈춘다"
  type        = string

  validation {
    condition     = length(trimspace(var.shared_network_id)) > 0
    error_message = "shared_network_id 는 비울 수 없다. 콘솔 Network > Guest Networks 에서 Shared Network 의 ID 를 복사해 넣는다."
  }
}

variable "node_root_disk_gb" {
  description = "노드 루트 디스크(GB). W11 기본은 20, 사용자 메뉴얼 권장은 40 이상. 학생 주 스토리지 한도 120GiB에서 3대 × 40 = 120으로 한도를 다 쓰므로 30(3대 합계 90GiB)으로 둔다"
  type        = number
  default     = 30
}

variable "ssh_public_key_path" {
  description = "노드에 넣을 SSH 공개키 파일 경로. 이 키로 컨트롤 노드에 cloud 계정으로 접속한다"
  type        = string
  default     = "~/.ssh/id_ed25519.pub"

  validation {
    condition     = fileexists(pathexpand(var.ssh_public_key_path))
    error_message = "공개키 파일이 없다. ssh-keygen -t ed25519 로 만든 뒤 경로를 확인한다(기본 ~/.ssh/id_ed25519.pub)."
  }
}
