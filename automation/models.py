from django.db import models


class TestResult(models.Model):
    test_case = models.CharField(max_length=255)
    url = models.URLField(max_length=4096)
    passed = models.BooleanField()
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        status = "Pass" if self.passed else "Fail"
        return f"{self.test_case} - {status}"