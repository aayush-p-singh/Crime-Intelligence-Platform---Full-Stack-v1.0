import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import org.neo4j.server.CommunityBootstrapper;

/** Private lifecycle wrapper for the pinned Community server; no extra network endpoint. */
public final class RecoveryServer {
    public static void main(String[] args) throws Exception {
        Path home = Path.of(args[0]);
        String instanceId = args[1];
        Path stopRequest = home.resolve("request-stop");
        CommunityBootstrapper server = new CommunityBootstrapper();
        int status = server.start(home, home.resolve("conf/neo4j.conf"), Map.of(), false, false);
        if (status != 0) System.exit(status);
        while (true) {
            if (Files.exists(stopRequest) && Files.readString(stopRequest).trim().equals(instanceId)) {
                Files.delete(stopRequest);
                System.exit(server.stop());
            }
            Thread.sleep(200);
        }
    }
}
