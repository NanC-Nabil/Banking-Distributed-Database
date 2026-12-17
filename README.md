\# Distributed Banking System



\## 1. Project Overview



This project implements a distributed banking system using CockroachDB and FastAPI. It demonstrates distributed database concepts through a multi-node database cluster, transaction processing, replication, fault tolerance, and concurrent workload testing.



\## 2. Technologies Used



\- \*\*CockroachDB:\*\* Distributed SQL database.

\- \*\*Docker \& Docker Compose:\*\* Deploying the database cluster.

\- \*\*Python:\*\* Backend development.

\- \*\*FastAPI:\*\* REST API implementation.

\- \*\*Psycopg 3:\*\* Database connectivity.

\- \*\*Locust:\*\* Load and performance testing.



\## 3. System Architecture



The system consists of:



\- Three CockroachDB nodes forming a distributed database cluster.

\- A banking database containing accounts, transfers, and ledger entries.

\- A FastAPI application that handles banking operations.

\- Locust scripts for load and idempotency testing.



\## 4. Database Design



The database contains three main tables:



\### Accounts

Stores customer account information, including account number, owner name, balance, currency, and account status.



\### Transfers

Stores transfer transactions, including source and destination accounts, amount, status, and idempotency key.



\### Ledger Entries

Records debit and credit entries associated with each transfer.



\## 5. Project Features



\- Create and retrieve bank accounts.

\- Perform money transfers between accounts.

\- Validate account status and currency compatibility.

\- Prevent transfers between the same account.

\- Prevent duplicate transfers using idempotency keys.

\- Handle transaction serialization retries.

\- Maintain account balances and ledger records consistently.

\- Support database connection failover across multiple nodes.



\## 6. Installation and Setup



\### Prerequisites



\- Docker Desktop

\- Python 3

\- Git



\### Step 1: Clone the Repository



```bash

git clone <https://github.com/NanC-Nabil/Banking-Distributed-Database>

cd Banking-Distributed-Database

```



\### Step 2: Configure Environment Variables



Create a `.env` file in the project directory:



```env

DATABASE\_URL=host=localhost,localhost,localhost port=26257,26258,26259 dbname=banking user=root sslmode=disable connect\_timeout=3

```



\### Step 3: Start the Database Cluster



```bash

docker compose up -d

```



\### Step 4: Install Python Dependencies



```bash

pip install -r requirements.txt

```



\### Step 5: Run the API



```bash

uvicorn main:app --reload

```



The API documentation is available at:



http://127.0.0.1:8000/docs



\## 7. Testing and Evaluation



\### Distributed Cluster Verification



\- Successfully deployed three CockroachDB nodes.

\- Verified that all three nodes were live.

\- Confirmed a replication factor of three.

\- Verified replicas for the accounts, transfers, and ledger\_entries tables.



\### Fault Tolerance Testing



A single-node failure test was performed.



The API continued processing requests while one database node was unavailable. The stopped node was restarted successfully, and the database remained accessible.



\### Load Testing



Locust was used to simulate concurrent banking transfers.



\*\*Recorded results:\*\*

\- Concurrent users: 20

\- Test duration: Approximately 1 minute

\- Total requests: 727

\- Failed requests: 0

\- Average response time: 109.98 ms

\- 95th percentile: 260 ms



All 727 transfers were successfully recorded.



\### Idempotency Testing



Repeated requests using the same idempotency key were tested.



\*\*Recorded results:\*\*

\- Total requests: 1,113

\- Failed requests: 0

\- Average response time: 66.75 ms

\- Database records for the tested key: 1



This verified that repeated requests for an already-processed transfer did not create additional transfer records.



\## 8. Project Structure



```text

Banking-Distributed-Database/

│

├── docker-compose.yml

├── banking\_schema.sql

├── db.py

├── main.py

├── locustfile.py

├── locustfile\_idempotency.py

├── requirements.txt

├── .gitignore

├── .env

└── README.md

```



\## 9. Notes



\- The `.env` file contains local database configuration and should not be uploaded to GitHub.

\- The `.venv` directory is excluded from version control.

\- The database cluster uses insecure mode for this local academic project setup. It is not intended for production deployment.

