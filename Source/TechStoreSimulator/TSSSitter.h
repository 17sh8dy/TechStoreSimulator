#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TSSSitter.generated.h"

class UAnimSequence;
class UTSSHumanComponent;

/**
 * Someone sitting on a bench, chatting, for as long as the level runs. The town subsystem seats a few on the park benches of
 * the art town (Scripts/place_town_in_store.py) at the start of play; `-TSSNoPeople` leaves the park empty.
 * The sitting clip is retargeted from the Fab animation packs (Scripts/retarget_npc_anims.py); without it nobody sits.
 */
UCLASS()
class ATSSSitter : public AActor
{
	GENERATED_BODY()

public:
	ATSSSitter();

	/** Casts a random person and plays this clip on a loop (the actor is placed at the seat, facing out). */
	void Sit(UAnimSequence* Clip);

	/** Seats people on the art town's park benches. Returns how many sat down. */
	static int32 SeatPark(UWorld* World);

	/** The park behind the shop, in world space (the art town's layout: road centre line at X 15 m). */
	static FBox2D ParkArea() { return FBox2D(FVector2D(-2560.f, -1310.f), FVector2D(-1410.f, 1310.f)); }

private:
	UPROPERTY() TObjectPtr<UTSSHumanComponent> Human;
};
