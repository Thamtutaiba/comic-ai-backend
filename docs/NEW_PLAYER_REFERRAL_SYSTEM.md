# Hệ Thống Tặng Quà Người Chơi Mới & Mời Bạn

## 🎯 Mục tiêu

1. **Tặng vũ khí random cho người chơi mới** - Khi tạo nhân vật mới
2. **Hệ thống mời bạn mới** - Người chơi cũ mời bạn mới (< 3 ngày), nhận quà (max 10 lần)

---

## 📊 Database Changes Cần Thiết

### 1. Thêm cột vào `Sys_Users_Detail`
```sql
ALTER TABLE Sys_Users_Detail 
ADD HasReceivedWelcomeGift BIT DEFAULT 0;
```

### 2. Tạo bảng `Referral_System`
```sql
CREATE TABLE Referral_System (
    ID INT PRIMARY KEY IDENTITY(1,1),
    InviterUserID INT NOT NULL,
    InvitedUserID INT NOT NULL,
    InviteDate DATETIME NOT NULL DEFAULT GETDATE(),
    RewardClaimed BIT DEFAULT 0
);
```

### 3. Tạo bảng `Referral_Rewards`
```sql
CREATE TABLE Referral_Rewards (
    UserID INT PRIMARY KEY,
    TotalInvites INT DEFAULT 0,
    TotalRewardsClaimed INT DEFAULT 0,
    LastInviteDate DATETIME
);
```

---

## 🔧 Implementation

### Stored Procedures cần tạo:
1. `SP_GiveWelcomeWeapon` - Tặng vũ khí cho người mới
2. `SP_Referral_InviteFriend` - Xử lý mời bạn mới

### C# Code cần thêm:
1. Entity classes trong `SqlDataProvider/Data/`
2. `ReferralBussiness.cs` trong `Bussiness/`
3. Sửa `RegisterPlayer` để gọi welcome gift

### PHP UI:
1. `wwwroot/module/referral-event.php` - UI event mời bạn

---

## 🚀 Next Steps

1. Verify database schema (CreateDate field)
2. Tìm TemplateID vũ khí tân thủ
3. Tạo SQL scripts
4. Viết C# code
5. Test & Deploy
