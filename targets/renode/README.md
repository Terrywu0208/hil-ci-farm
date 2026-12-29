# Renode target（P1）

狀態：介面已定、等 P1 合約交付後實作（見 docs/interfaces/p1-contract.md）。
設計要點（定案計畫 §2.1）：renode-test（Robot）為測試入口、.resc 每場景一份、
載入 macro 叫 `load` 不叫 `reset`、AdvanceImmediately 開、等待全用虛擬時間、
UART 存檔用 CreateFileBackend 立即 flush、版本鎖定並寫入 meta.json。
