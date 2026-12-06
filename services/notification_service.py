from db import execute, query

def create_notification(notif_type, message, link_url=None):
    """Create a new notification for admins."""
    execute(
        "INSERT INTO notifications (type, message, link_url) VALUES (%s, %s, %s)",
        (notif_type, message, link_url)
    )

def get_unread_notifications():
    """Get all unread notifications."""
    return query("SELECT * FROM notifications WHERE is_read=0 ORDER BY created_at DESC")

def mark_notification_read(notif_id):
    """Mark a notification as read."""
    execute("UPDATE notifications SET is_read=1 WHERE id=%s", (notif_id,))

def mark_all_notifications_read():
    """Mark all notifications as read."""
    execute("UPDATE notifications SET is_read=1")
