# KisaanConnect progress

Project folder: `C:\kisaanConnect`. Stack: Flask, MySQL/MariaDB in XAMPP, and Python 3.12.

## Where we stopped

- Farmer and buyer dashboards are linked from the simplified navbar.
- Mandi prices are imported from AGMARKNET via data.gov.in, stored in MySQL, and displayed alongside MSP comparisons. A Windows scheduled task is configured for daily imports.
- Buyers can post requirements to `buyer_requirements`.
- Farmers can browse open requirements at `/buyer-requirements`.
- Farmer responses have not been implemented. The `requirement_responses` table was proposed and is pending creation.

## Next step

In phpMyAdmin, select `farmbridge` and run this once if the table does not already exist:

```sql
CREATE TABLE requirement_responses (
    response_id INT AUTO_INCREMENT PRIMARY KEY,
    requirement_id INT NOT NULL,
    farmer_id INT NOT NULL,
    quantity DECIMAL(10,2) NOT NULL,
    expected_price DECIMAL(10,2) NOT NULL,
    message TEXT DEFAULT NULL,
    status ENUM('Pending', 'Accepted', 'Rejected') DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_farmer_requirement (requirement_id, farmer_id),
    FOREIGN KEY (requirement_id) REFERENCES buyer_requirements(requirement_id),
    FOREIGN KEY (farmer_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

Then add the farmer response form and link it from each requirement card. The response quantity and price use the buyer's requested unit. Finally, add a buyer view for reviewing and accepting or rejecting responses.

Run the local app from PowerShell with XAMPP MySQL running:

```powershell
cd C:\kisaanConnect
.\.venv\Scripts\python.exe app.py
```
