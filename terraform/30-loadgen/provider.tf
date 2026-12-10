# k6 부하 테스트용 VM. A안(학생 한도)에서는 남는 vCPU가 없어 apply하지 않는다.
# 한도 증설이 승인된 뒤에만 apply한다. 그 전에는 k6를 클러스터 안 Job으로 돌린다.
terraform {
  required_providers {
    cloudstack = {
      source  = "cloudstack/cloudstack"
      version = "~> 0.5.0"
    }
  }
  required_version = ">= 1.0"
}

provider "cloudstack" {
  api_url    = var.api_url
  api_key    = var.api_key
  secret_key = var.secret_key
}
