# Self-Healing Test Checklist

## Muc tieu

Checklist nay dung de xac nhan self-healing dang:

- fallback dung luc khi selector thuong yeu di
- khong click nham nut nguy hiem
- de lai du dau vet trong `screenshots/healing/`
- van hoan tat dung buoc nghiep vu cua tung platform

## Dau hieu pass/fail chung

Pass khi:

- engine van di qua dung step du selector goc khong on dinh
- neu co heal that bai, file JSON trong `screenshots/healing/` noi dung hop ly
- voi action nguy hiem (`publish`, `share`, `schedule`, `post`), bot khong click som va khong click nham

Fail khi:

- bot dung o buoc dang le fallback duoc
- bot click nham nut gan giong ten
- bot bao thanh cong nhung UI chua chuyen trang thai dung
- log healing lap lai cung mot loi ma khong co fallback hop le

## Artifact can xem

- Thu muc: `screenshots/healing/`
- Can xem 4 truong:
  - `action`
  - `reason`
  - `threshold`
  - `candidates`

Doc nhanh:

- `below-threshold`: co tim thay ung vien, nhung diem chua du
- `dangerous-insufficient-signals`: action nguy hiem bi chan, tranh click nham
- `no-candidates`: khong tim thay ung vien hop le

## Xac nhan X

### Muc tieu

Xac nhan engine X co the:

1. mo compose popup
2. upload media
3. mo lich
4. confirm lich
5. quay lai popup compose
6. bam `Schedule`
7. chi ket thuc khi popup compose dong that

### Cach test

1. Chay X voi `click_post=True`.
2. Thu 2 kich thuoc cua cua so:
   - maximize
   - resize nho hon
3. Quan sat terminal va folder `screenshots/healing/`.
4. Neu can, lap lai trong UI dang toi va dang sang.

### Tieu chi pass

- khong nham home composer voi compose dialog
- neu direct selector khong an, self-healing van co the mo `Schedule post`
- sau khi confirm lich, popup compose phai dong that moi duoc bao thanh cong

### Diagnostic da ghi nhan

Hai file duoi day cho thay X tung gap bai test that:

- `screenshots/healing/20260612_001915_290605_X_open_schedule_option.json`
- `screenshots/healing/20260612_000846_321723_X_open_schedule_option.json`

Tom tat:

- `action`: `open_schedule_option`
- `reason`: `below-threshold`
- candidate tim thay duoc la `button[data-testid='scheduleOption']`
- `aria_label`: `Schedule post`
- score: `33`
- threshold: `50`

Y nghia:

- self-healing co nhin thay dung nut
- nhung bo diem luc do chua du manh de tu tin click
- day la case rat tot de test lai sau moi lan chinh scoring

## Xac nhan Meta

### Muc tieu

Xac nhan Meta co the:

1. di qua `Details -> Edit -> Share`
2. mo dung `Schedule` method
3. khong click nham footer publish/share qua som
4. chi bam `Share/Schedule` cuoi khi tin hieu du manh

### Cach test

1. Chay Meta trong cua so maximize.
2. Resize cua so rong/hep hon 1 lan nua.
3. Kiem tra flow:
   - chon video
   - qua tab
   - mo schedule
   - luu active times
   - bam publish/share cuoi

### Tieu chi pass

- tab transition thanh cong
- schedule method khong bam nham footer button
- final share button chi duoc click khi dung vi tri va dung context

### Diagnostic da ghi nhan

Hai file duoi day cho thay Meta da tung chon dung "Share" nhung bi chan vi action nguy hiem:

- `screenshots/healing/20260611_235939_142829_Meta_publish.json`
- `screenshots/healing/20260610_230744_326911_Meta_publish.json`

Tom tat:

- `action`: `publish`
- `reason`: `dangerous-insufficient-signals`
- candidate:
  - `selector`: `button`
  - `text`: `Share`
  - score: `35`
  - signal: `exact-text`

Y nghia:

- healer thay text dung
- nhung vi day la action nguy hiem, chi co moi text la chua du
- co che chan nay la dung, khong phai loi

## Xac nhan YouTube

### Muc tieu

YouTube da on dinh nhat, nen test self-healing theo huong regression:

1. upload
2. dien title/description
3. qua cac buoc `Next`
4. mo lich
5. dat ngay gio
6. schedule

### Tieu chi pass

- khong bi kẹt o cac nut `Next`
- dropdown/popup schedule van thao tac duoc
- khong click nham luc dropdown hashtag hay popup phu dang mo

## Xac nhan Threads

### Muc tieu

1. mo `New thread`
2. attach video
3. dien mo ta
4. mo lich
5. chon ngay gio
6. confirm/done
7. schedule/post

### Tieu chi pass

- phan biet dung `Schedule` va `Post Options`
- nhan dung `Done/Xong`
- AM/PM hoac SA/CH duoc chon dung

## Khi nao nen ket luan self-healing "hoat dong dung"

Co the ket luan dat khi cung mot engine:

- vuot qua duoc it nhat 3 lan test lien tiep
- co it nhat 1 lan resize cua so
- co it nhat 1 lan direct selector yeu nhung fallback van thanh cong
- khong co false positive o action nguy hiem

## Goi y quy trinh test ngan moi lan nang cap

1. Xoa nhung JSON healing cu khong con lien quan neu muon nhin artifact moi ro hon.
2. Chay Meta 1 vong.
3. Chay X 1 vong.
4. Neu ca hai on, moi mo rong sang Threads/TikTok/YouTube.
5. Sau moi vong, doc nhanh `reason` trong cac file JSON moi.
