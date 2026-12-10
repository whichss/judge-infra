variable "api_url" {
  description = "CloudStack API 엔드포인트"
  type        = string
  default     = "https://dku.kloud.zone/client/api"
}

variable "api_key" {
  description = "CloudStack API Key"
  type        = string
  sensitive   = true
}

variable "secret_key" {
  description = "CloudStack Secret Key"
  type        = string
  sensitive   = true
}

variable "name_prefix" {
  description = "이름 접미사(학번). VM 이름은 k6-<name_prefix>"
  type        = string
}

variable "shared_network_id" {
  description = "VM을 올릴 Shared Network 의 ID"
  type        = string

  validation {
    condition     = length(trimspace(var.shared_network_id)) > 0
    error_message = "shared_network_id 는 비울 수 없다."
  }
}

variable "ssh_public_key_path" {
  description = "VM의 ubuntu 계정에 넣을 SSH 공개키 경로"
  type        = string
  default     = "~/.ssh/id_ed25519.pub"

  validation {
    condition     = fileexists(pathexpand(var.ssh_public_key_path))
    error_message = "공개키 파일이 없다. ssh-keygen -t ed25519 로 만든다."
  }
}
