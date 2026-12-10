# W9 Part C의 cloudstack_instance를 k6용으로 바꾼 것.
# 비밀번호 로그인은 끄고 SSH 키로만 접속한다.
resource "cloudstack_instance" "k6" {
  name             = "k6-${var.name_prefix}"
  display_name     = "k6-${var.name_prefix}"
  service_offering = data.cloudstack_service_offering.small.id
  network_id       = var.shared_network_id
  template         = data.cloudstack_template.ubuntu.id
  zone             = data.cloudstack_zone.dku.name
  root_disk_size   = 20
  expunge          = true # destroy 때 볼륨까지 지워 한도를 바로 돌려받는다

  user_data = templatefile("${path.module}/templates/cloud-init.tftpl", {
    role           = "k6"
    ssh_public_key = trimspace(file(pathexpand(var.ssh_public_key_path)))
  })
}
