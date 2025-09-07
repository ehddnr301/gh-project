# CMD

- `sudo mkdir -p /mnt/minio-data`
- `sudo mount /dev/nvme0n1p2 /mnt/minio-data`
- `kubectl apply -f minio-pv.yaml`
- `kubectl apply -f minio-pvc.yaml`
- `kubectl get pv,pvc`

