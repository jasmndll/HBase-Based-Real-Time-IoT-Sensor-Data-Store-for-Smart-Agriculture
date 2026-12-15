package com.agri.iot.exception;

public class HBaseStorageException extends RuntimeException {
    public HBaseStorageException(String message, Throwable cause) {
        super(message, cause);
    }

    public HBaseStorageException(String message) {
        super(message);
    }
}
