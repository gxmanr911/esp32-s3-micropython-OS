def main():
    # The function to run the app.
    import hardware as hw

    screen = hw.Screen()
    screen.clear()
    screen.center_text("HELLO", 200, hw.GREEN)

    speaker = hw.Speaker()
    speaker.tone(440, 300)
    x=http_get("google.com") 
    screen = hw.Screen()
    screen.center_text(x, 200, hw.GREEN)   
    speaker.close()


if __name__ == "__main__":
    main()

