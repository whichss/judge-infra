output "k6_ip" {
  description = "k6 VM IP. VPN 연결 후 ssh ubuntu@<k6_ip>"
  value       = cloudstack_instance.k6.ip_address
}
