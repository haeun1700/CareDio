
# from ..db.models.audit import AuditLog
# from ..db.session import SessionAudit


# def write_audit_log(task_id: str, user_id: str, task_name: str, content: dict):
#     # 비동기가 아닌 일반 함수로 작성 (백그라운드 태스크용)
#     db = SessionAudit()
#     try:
#         new_log = AuditLog(
#             task_id=task_id,
#             user_id=user_id,
#             task_name=task_name,
#             content=content
#         )
#         db.add(new_log)
#         db.commit()
#     except Exception as ex:
#         db.rollback()
#         print(f"Audit Log Error: {ex}")
#     finally:
#         db.close()

