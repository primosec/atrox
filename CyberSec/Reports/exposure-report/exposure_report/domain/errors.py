from __future__ import annotations


class ExposureReportError(Exception):
    pass


class InvalidInputError(ExposureReportError):
    pass


class InputDirectoryError(InvalidInputError):
    pass


class OutputDirectoryError(InvalidInputError):
    pass


class FileReadError(ExposureReportError):
    pass


class DocumentError(ExposureReportError):
    pass


class ReportWriteError(ExposureReportError):
    pass
