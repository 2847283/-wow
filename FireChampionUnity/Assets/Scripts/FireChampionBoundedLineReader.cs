using System.IO;
using System.Text;

public enum FireChampionBoundedLineStatus
{
    EndOfStream,
    Line,
    TooLong
}

public static class FireChampionBoundedLineReader
{
    public static FireChampionBoundedLineStatus ReadLine(TextReader reader, int maximumCharacters, out string line)
    {
        line = "";
        if (reader == null || maximumCharacters <= 0)
        {
            return FireChampionBoundedLineStatus.EndOfStream;
        }

        StringBuilder builder = new StringBuilder(maximumCharacters);
        while (true)
        {
            int next = reader.Read();
            if (next < 0)
            {
                if (builder.Length == 0)
                {
                    return FireChampionBoundedLineStatus.EndOfStream;
                }

                line = builder.ToString();
                return FireChampionBoundedLineStatus.Line;
            }

            char value = (char)next;
            if (value == '\n')
            {
                line = builder.ToString();
                return FireChampionBoundedLineStatus.Line;
            }

            if (value == '\r')
            {
                if (reader.Peek() == '\n')
                {
                    reader.Read();
                }

                line = builder.ToString();
                return FireChampionBoundedLineStatus.Line;
            }

            if (builder.Length >= maximumCharacters)
            {
                return FireChampionBoundedLineStatus.TooLong;
            }

            builder.Append(value);
        }
    }
}
